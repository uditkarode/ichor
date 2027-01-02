// The system calls behind `start.blood`. All texts are UTF-8.
#ifdef _WIN32
#include <windows.h>

#define LONGEST 32768

static int wide(const char *text, wchar_t *out) { return MultiByteToWideChar(CP_UTF8, 0, text, -1, out, LONGEST) > 0; }

int ichor_start_enter(const char *folder) {
    static wchar_t to[LONGEST];
    return wide(folder, to) && SetCurrentDirectoryW(to);
}

// Programs with windows have no console, so whatever they print goes nowhere before this.
int ichor_start_log(const char *file) {
    static wchar_t name[LONGEST];
    if (!wide(file, name)) return 0;
    HANDLE h = CreateFileW(name, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    return h != INVALID_HANDLE_VALUE && SetStdHandle(STD_OUTPUT_HANDLE, h) && SetStdHandle(STD_ERROR_HANDLE, h);
}

int ichor_start_tell(const char *title, const char *text) {
    static wchar_t name[LONGEST], words[LONGEST];
    if (!wide(title, name) || !wide(text, words)) return 0;
    return MessageBoxW(NULL, words, name, MB_OK | MB_ICONWARNING | MB_SETFOREGROUND) != 0;
}

int ichor_start_again(const char *program, const char *words) {
    static wchar_t name[LONGEST];
    // The new process gets the same line of words as this one.
    (void)words;
    STARTUPINFOW how = { sizeof how };
    PROCESS_INFORMATION made;
    if (!wide(program, name) || !CreateProcessW(name, GetCommandLineW(), NULL, NULL, FALSE, 0, NULL, NULL, &how, &made)) return 0;
    ExitProcess(0);
}
#else
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef __APPLE__
#include <CoreFoundation/CoreFoundation.h>
#endif

int ichor_start_enter(const char *folder) { return chdir(folder) == 0; }

int ichor_start_log(const char *file) {
    int fd = open(file, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return 0;
    int done = dup2(fd, 1) >= 0 && dup2(fd, 2) >= 0;
    close(fd);
    return done;
}

#ifdef __APPLE__
int ichor_start_tell(const char *title, const char *text) {
    CFStringRef a = CFStringCreateWithCString(NULL, title, kCFStringEncodingUTF8), b = CFStringCreateWithCString(NULL, text, kCFStringEncodingUTF8);
    CFOptionFlags answer;
    return a && b && CFUserNotificationDisplayAlert(0, kCFUserNotificationStopAlertLevel, NULL, NULL, NULL, a, b, CFSTR("OK"), NULL, NULL, &answer) == 0;
}
#else
// Linux has no message window of its own, so this uses the first program for that which is installed.
int ichor_start_tell(const char *title, const char *text) {
    char option[256];
    snprintf(option, sizeof option, "--title=%s", title);
    const char *const ways[][6] = {
        { "kdialog", option, "--error", text, NULL },
        { "zenity", "--error", "--no-markup", option, "--text", text },
        { "xmessage", "-center", text, NULL },
        { "notify-send", title, text, NULL },
    };
    for (size_t i = 0; i < sizeof ways / sizeof *ways; i++) {
        pid_t child = fork();
        if (child == 0) {
            const char *words[7] = { 0 };
            for (int k = 0; k < 6 && ways[i][k]; k++) words[k] = ways[i][k];
            execvp(words[0], (char *const *)words);
            _exit(127);
        }
        int status = 0;
        if (child < 0 || waitpid(child, &status, 0) < 0) return 0;
        // The shell's number for a program that is not there. Others end with 1 when someone closes the window.
        if (WIFEXITED(status) && WEXITSTATUS(status) != 127) return 1;
    }
    return 0;
}
#endif

int ichor_start_again(const char *program, const char *words) {
    // start_again passes a sequence of netstrings. Make a writable copy
    // before replacing each comma with the terminator execv needs.
    size_t bytes = strlen(words);
    char *copy = strdup(words);
    char **list = calloc(bytes / 3 + 2, sizeof *list);
    if (copy && list) {
        size_t count = 1;
        list[0] = (char *)program;
        char *at = copy, *end = copy + bytes;
        while (at < end) {
            char *colon;
            unsigned long n = strtoul(at, &colon, 10);
            if (colon == at || *colon != ':' || n >= (size_t)(end - colon - 1)) goto error;
            at = colon + 1;
            if (at[n] != ',') goto error;
            list[count++] = at;
            at[n] = 0;
            at += n + 1;
        }
        execv(program, list);
    }
error:
    free(list);
    free(copy);
    return 0;
}
#endif
