// A JavaScript engine whose code can ask the program around it something and wait for the answer. The scripts run on a
// stack of their own, so a question is a return to the caller, and the answer is the next call.

#define MINICORO_IMPL
#include "minicoro/minicoro.h"
#include "quickjs/quickjs.h"

#include <stdlib.h>
#include <string.h>
#include <time.h>

#define STACK (2 * 1024 * 1024)
#define STACK_FOR_SCRIPTS (STACK - 256 * 1024)
#define MOST_MEMORY ((size_t)1024 * 1024 * 1024)

enum { DONE = 0, ASKS = 1, FAILED = 2 };
enum { NUMBERS = 0, TEXT = 1, BYTES = 2 };

typedef struct { char *name; char *source; size_t length; } Module;
typedef struct { char *at; size_t length, room; } Text;

typedef struct {
    JSRuntime *runtime;
    JSContext *context;
    mco_coro *routine;
    Module *modules;
    size_t module_count;
    int state;
    // What a call takes and gives, and what a question asks.
    Text name, argument, result, trace, asked, bytes, answer;
    double *numbers;
    size_t number_count, number_room;
    double *answers;
    size_t answer_count, answer_room;
    int answered;
    // How often the engine may look up before a call counts as endless.
    long patience, waited;
    int ran_out;
    // How often it looked up at all, and how many questions there were.
    double looked, questions;
} Script;

static void put(Text *t, const char *from, size_t length) {
    if (t->room < length + 1) {
        t->room = length * 2 + 64;
        t->at = realloc(t->at, t->room);
    }
    if (length) memcpy(t->at, from, length);
    t->at[length] = 0;
    t->length = length;
}

static void add(Text *t, const void *from, size_t length) {
    if (t->room < t->length + length) {
        t->room = t->length + length;
        t->at = realloc(t->at, t->room);
    }
    if (length) memcpy(t->at + t->length, from, length);
    t->length += length;
}

static void put_value(JSContext *c, Text *t, JSValueConst v) {
    size_t n = 0;
    const char *s = JS_ToCStringLen(c, &n, v);
    put(t, s ? s : "", s ? n : 0);
    if (s) JS_FreeCString(c, s);
    else JS_FreeValue(c, JS_GetException(c));
}

static int look_up(JSContext *c, void *opaque) {
    Script *s = opaque;
    (void)c;
    s->looked++;
    if (++s->waited <= s->patience) return 0;
    s->ran_out = 1;
    return 1;
}

static int has_module(Script *s, const char *name, size_t length) {
    for (size_t i = 0; i < s->module_count; i++) if (!strncmp(s->modules[i].name, name, length) && !s->modules[i].name[length]) return 1;
    return 0;
}

// The full name of what a module imports. A name that begins with a dot is beside the module, and .js at its end can be left out.
static char *full_name(JSContext *c, const char *from, const char *name, void *opaque) {
    char *out = js_malloc(c, strlen(from) + strlen(name) + 4);
    if (!out) return NULL;
    size_t n = 0;
    if (*name == '.') {
        const char *slash = strrchr(from, '/');
        n = slash ? (size_t)(slash - from) : 0;
        memcpy(out, from, n);
        for (;;) {
            if (!strncmp(name, "./", 2)) name += 2;
            else if (!strncmp(name, "../", 3)) {
                name += 3;
                while (n && out[--n] != '/') {}
            } else break;
        }
        if (n) out[n++] = '/';
    }
    strcpy(out + n, name);
    n = strlen(out);
    if (!has_module(opaque, out, n)) {
        strcpy(out + n, ".js");
        if (!has_module(opaque, out, n + 3)) out[n] = 0;
    }
    return out;
}

static JSModuleDef *load_module(JSContext *c, const char *name, void *opaque) {
    Script *s = opaque;
    for (size_t i = 0; i < s->module_count; i++) {
        if (strcmp(s->modules[i].name, name)) continue;
        JSValue f = JS_Eval(c, s->modules[i].source, s->modules[i].length, name, JS_EVAL_TYPE_MODULE | JS_EVAL_FLAG_COMPILE_ONLY);
        if (JS_IsException(f)) return NULL;
        JSModuleDef *m = JS_VALUE_GET_PTR(f);
        JS_FreeValue(c, f);
        return m;
    }
    JS_ThrowReferenceError(c, "there is no module %s", name);
    return NULL;
}

static void need(double **list, size_t *room, size_t count) {
    if (*room >= count) return;
    *room = count * 2;
    *list = realloc(*list, *room * sizeof(double));
}

// ask(what, text, ...numbers), ask(what, text, [numbers]) or ask(what, text, ...ArrayBuffers): what the program answers, a
// text, an array of numbers or an ArrayBuffer.
static JSValue ask(JSContext *c, JSValueConst self, int count, JSValueConst *args) {
    Script *s = JS_GetContextOpaque(c);
    (void)self;
    s->questions++;
    put_value(c, &s->name, count > 0 ? args[0] : JS_UNDEFINED);
    if (count > 1 && !JS_IsUndefined(args[1])) put_value(c, &s->asked, args[1]);
    else put(&s->asked, "", 0);
    int64_t n = count > 2 ? count - 2 : 0;
    s->bytes.length = 0;
    if (n && JS_IsArrayBuffer(args[2])) {
        for (int i = 2; i < count; i++) {
            if (!JS_IsArrayBuffer(args[i])) return JS_ThrowTypeError(c, "ask takes ArrayBuffers beside an ArrayBuffer");
            size_t length;
            uint8_t *b = JS_GetArrayBuffer(c, &length, args[i]);
            add(&s->bytes, b, length);
        }
        n = 0;
    } else if (n == 1 && JS_IsArray(args[2])) {
        if (JS_GetLength(c, args[2], &n)) return JS_EXCEPTION;
        need(&s->numbers, &s->number_room, n);
        for (int64_t i = 0; i < n; i++) {
            JSValue v = JS_GetPropertyInt64(c, args[2], i);
            int bad = JS_ToFloat64(c, &s->numbers[i], v);
            JS_FreeValue(c, v);
            if (bad) return JS_EXCEPTION;
        }
    } else {
        need(&s->numbers, &s->number_room, n);
        for (int64_t i = 0; i < n; i++) if (JS_ToFloat64(c, &s->numbers[i], args[i + 2])) return JS_EXCEPTION;
    }
    s->number_count = n;
    s->state = ASKS;
    mco_yield(s->routine);
    if (s->answered == TEXT) return JS_NewStringLen(c, s->answer.at, s->answer.length);
    if (s->answered == BYTES) return JS_NewArrayBufferCopy(c, (uint8_t *)s->answer.at, s->answer.length);
    JSValue out = JS_NewArray(c);
    for (size_t i = 0; i < s->answer_count; i++) JS_SetPropertyUint32(c, out, (uint32_t)i, JS_NewFloat64(c, s->answers[i]));
    return out;
}

// breathe(): a call that goes on for long, as a test does, says that it is not stuck. Returns the seconds that the processor
// worked for this thread, which other programs on a busy computer don't add to.
static JSValue breathe(JSContext *c, JSValueConst self, int count, JSValueConst *args) {
    (void)self, (void)count, (void)args;
    ((Script *)JS_GetContextOpaque(c))->waited = 0;
    struct timespec t;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    return JS_NewFloat64(c, t.tv_sec + t.tv_nsec * 1e-9);
}

// steps(): how much work the scripts did so far. A step is a call of a function, a jump in the code or an eighth of a new object,
// and some hundred take a microsecond. The engine looks up after ten thousand of them, so it goes up by that.
#define QUESTION_STEPS 80
static JSValue steps(JSContext *c, JSValueConst self, int count, JSValueConst *args) {
    (void)self, (void)count, (void)args;
    Script *s = JS_GetContextOpaque(c);
    return JS_NewFloat64(c, s->looked * 10000 + s->questions * QUESTION_STEPS);
}

static int fail(Script *s) {
    JSContext *c = s->context;
    JSValue e = JS_GetException(c);
    if (s->ran_out) put(&s->result, "this never ends", 15);
    else put_value(c, &s->result, e);
    put(&s->trace, "", 0);
    if (JS_IsObject(e)) {
        JSValue t = JS_GetPropertyStr(c, e, "stack");
        if (!JS_IsUndefined(t)) put_value(c, &s->trace, t);
        JS_FreeValue(c, t);
    }
    JS_FreeValue(c, e);
    return FAILED;
}

// Runs what waits for a promise. Returns whether one of them failed.
static int run_waiting(Script *s) {
    JSContext *c;
    int n;
    while ((n = JS_ExecutePendingJob(s->runtime, &c)) > 0) {}
    return n < 0;
}

static int run_module(Script *s) {
    JSContext *c = s->context;
    JSValue v = JS_Eval(c, s->argument.at, s->argument.length, s->name.at, JS_EVAL_TYPE_MODULE);
    if (JS_IsException(v) || run_waiting(s)) { JS_FreeValue(c, v); return fail(s); }
    if (JS_PromiseState(c, v) == JS_PROMISE_REJECTED) {
        JS_Throw(c, JS_PromiseResult(c, v));
        JS_FreeValue(c, v);
        return fail(s);
    }
    JS_FreeValue(c, v);
    put(&s->result, "", 0);
    return DONE;
}

static int run_function(Script *s) {
    JSContext *c = s->context;
    JSValue all = JS_GetGlobalObject(c);
    JSValue f = JS_GetPropertyStr(c, all, s->name.at);
    JSValue argument = JS_NewStringLen(c, s->argument.at, s->argument.length);
    JSValue v = JS_Call(c, f, all, 1, (JSValueConst *)&argument);
    JS_FreeValue(c, argument);
    JS_FreeValue(c, f);
    JS_FreeValue(c, all);
    if (JS_IsException(v) || run_waiting(s)) { JS_FreeValue(c, v); return fail(s); }
    if (JS_IsUndefined(v)) put(&s->result, "", 0);
    else put_value(c, &s->result, v);
    JS_FreeValue(c, v);
    return DONE;
}

static void run_calls(mco_coro *routine) {
    Script *s = mco_get_user_data(routine);
    JS_UpdateStackTop(s->runtime);
    for (;;) {
        s->state = s->state == 100 ? run_module(s) : run_function(s);
        mco_yield(routine);
    }
}

void *ichor_script_new(void) {
    Script *s = calloc(1, sizeof *s);
    s->runtime = JS_NewRuntime();
    s->context = JS_NewContext(s->runtime);
    JS_SetContextOpaque(s->context, s);
    JS_SetMaxStackSize(s->runtime, STACK_FOR_SCRIPTS);
    JS_SetMemoryLimit(s->runtime, MOST_MEMORY);
    JS_SetInterruptHandler(s->runtime, look_up, s);
    JS_SetModuleLoaderFunc(s->runtime, full_name, load_module, s);
    JSValue all = JS_GetGlobalObject(s->context);
    JS_SetPropertyStr(s->context, all, "ask", JS_NewCFunction(s->context, ask, "ask", 2));
    JS_SetPropertyStr(s->context, all, "breathe", JS_NewCFunction(s->context, breathe, "breathe", 0));
    JS_SetPropertyStr(s->context, all, "steps", JS_NewCFunction(s->context, steps, "steps", 0));
    JS_FreeValue(s->context, all);
    mco_desc d = mco_desc_init(run_calls, STACK);
    d.user_data = s;
    if (mco_create(&s->routine, &d) != MCO_SUCCESS) abort();
    return s;
}

void ichor_script_drop(void *script) {
    Script *s = script;
    // A call that waits for an answer holds values on its stack. They go with the runtime's memory.
    int waits = s->state == ASKS;
    mco_destroy(s->routine);
    if (!waits) {
        JS_FreeContext(s->context);
        JS_FreeRuntime(s->runtime);
    }
    for (size_t i = 0; i < s->module_count; i++) { free(s->modules[i].name); free(s->modules[i].source); }
    free(s->modules);
    free(s->name.at); free(s->argument.at); free(s->result.at); free(s->trace.at); free(s->asked.at); free(s->bytes.at); free(s->answer.at);
    free(s->numbers); free(s->answers);
    free(s);
}

void ichor_script_add(void *script, const uint8_t *name, size_t name_length, const uint8_t *source, size_t length) {
    Script *s = script;
    s->modules = realloc(s->modules, (s->module_count + 1) * sizeof(Module));
    Module *m = &s->modules[s->module_count++];
    m->name = calloc(1, name_length + 1);
    memcpy(m->name, name, name_length);
    m->source = malloc(length + 1);
    if (length) memcpy(m->source, source, length);
    m->source[length] = 0;
    m->length = length;
}

int ichor_script_call(void *script, const uint8_t *name, size_t name_length, const uint8_t *argument, size_t length, int is_module, int64_t patience) {
    Script *s = script;
    put(&s->name, (const char *)name, name_length);
    put(&s->argument, (const char *)argument, length);
    s->state = is_module ? 100 : 101;
    s->patience = (long)patience;
    s->waited = 0;
    s->ran_out = 0;
    mco_resume(s->routine);
    return s->state;
}

int ichor_script_answer(void *script, const double *numbers, size_t count, const uint8_t *text, size_t length, int is_text) {
    Script *s = script;
    s->answered = is_text ? TEXT : NUMBERS;
    if (is_text) put(&s->answer, (const char *)text, length);
    need(&s->answers, &s->answer_room, count);
    if (count) memcpy(s->answers, numbers, count * sizeof(double));
    s->answer_count = count;
    mco_resume(s->routine);
    return s->state;
}

int ichor_script_answer_bytes(void *script, const uint8_t *bytes, size_t length) {
    Script *s = script;
    s->answered = BYTES;
    put(&s->answer, (const char *)bytes, length);
    mco_resume(s->routine);
    return s->state;
}

size_t ichor_script_bytes_length(void *script) { return ((Script *)script)->bytes.length; }

void ichor_script_bytes(void *script, uint8_t *to) {
    Script *s = script;
    if (s->bytes.length) memcpy(to, s->bytes.at, s->bytes.length);
}

static Text *text_of(Script *s, int which) {
    Text *all[] = {&s->result, &s->trace, &s->name, &s->asked};
    return all[which];
}

size_t ichor_script_length(void *script, int which) { return which == 4 ? ((Script *)script)->number_count : text_of(script, which)->length; }

void ichor_script_text(void *script, int which, uint8_t *to) {
    Text *t = text_of(script, which);
    if (t->length) memcpy(to, t->at, t->length);
}

void ichor_script_numbers(void *script, double *to) {
    Script *s = script;
    if (s->number_count) memcpy(to, s->numbers, s->number_count * sizeof(double));
}
