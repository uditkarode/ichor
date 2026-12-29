// What the engine needs of Windows itself: a window, for `pkg/vulkan/windows.blood`, and libraries that load at run time.
#include <deque>
#include <string>
#include <windows.h>
#include <windowsx.h>
#include <xinput.h>

static std::wstring wide(const char *text) {
    int n = MultiByteToWideChar(CP_UTF8, 0, text, -1, nullptr, 0);
    std::wstring out(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, text, -1, out.data(), n);
    out.resize(n - 1);
    return out;
}

// A name with a folder is a path from where the engine runs, and what that library needs may be next to it.
extern "C" void *dlopen(const char *name, int) {
    std::wstring w = wide(name);
    if (w.find(L'/') == std::wstring::npos) return LoadLibraryExW(w.c_str(), nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    wchar_t full[MAX_PATH];
    DWORD n = GetFullPathNameW(w.c_str(), MAX_PATH, full, nullptr);
    return n && n < MAX_PATH ? LoadLibraryExW(full, nullptr, LOAD_WITH_ALTERED_SEARCH_PATH) : nullptr;
}

extern "C" void *dlsym(void *library, const char *name) { return (void *)GetProcAddress((HMODULE)library, name); }

// As in `pkg/vulkan/windows.blood`.
enum : uint32_t { KEY_UP, KEY_DOWN, MOUSE, CLICK, SCROLL, CLOSE, TYPED };
struct Event { uint32_t kind, code; float x, y; };
struct About {
    HINSTANCE program;
    HWND window;
    double rate;
    uint32_t width, height, focused, hidden;
};

struct Pane {
    HWND window = nullptr;
    std::deque<Event> events;
    bool grabbed = false, focused = false, control = false, full = false;
    WINDOWPLACEMENT before = { sizeof before };
    // Pictures a second of its screen, or 0 when that has to be asked for.
    double rate = 0;
    // Where a mouse that tells places, as in a remote session, was last.
    LONG at_x = 0, at_y = 0;
    bool at = false;
};

static const WORD SCAN_CONTROL = 29, SCAN_F = 33, SCAN_Q = 16, SCAN_F11 = 87;

// Holds the pointer inside the window, or lets it go.
static void hold(Pane *p) {
    if (!p->grabbed || !p->focused) { ClipCursor(nullptr); return; }
    RECT r;
    GetClientRect(p->window, &r);
    MapWindowPoints(p->window, nullptr, (POINT *)&r, 2);
    ClipCursor(&r);
}

static void change_size(Pane *p) {
    LONG style = GetWindowLongW(p->window, GWL_STYLE);
    if (p->full) {
        SetWindowLongW(p->window, GWL_STYLE, style | WS_OVERLAPPEDWINDOW);
        SetWindowPlacement(p->window, &p->before);
        SetWindowPos(p->window, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED);
    } else {
        MONITORINFO m = { sizeof m };
        GetMonitorInfoW(MonitorFromWindow(p->window, MONITOR_DEFAULTTONEAREST), &m);
        GetWindowPlacement(p->window, &p->before);
        SetWindowLongW(p->window, GWL_STYLE, style & ~WS_OVERLAPPEDWINDOW);
        RECT r = m.rcMonitor;
        SetWindowPos(p->window, HWND_TOP, r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_FRAMECHANGED);
    }
    p->full = !p->full;
}

// Keys that Windows tells from those of the number pad with a bit, as Linux numbers them.
static WORD number(LPARAM about) {
    WORD scan = HIWORD(about) & 0xff;
    if (!(HIWORD(about) & KF_EXTENDED)) return scan;
    switch (scan) {
        case 71: return 102;
        case 72: return 103;
        case 75: return 105;
        case 77: return 106;
        case 79: return 107;
        case 80: return 108;
        case 83: return 111;
        default: return scan;
    }
}

static void press(Pane *p, WPARAM key, LPARAM about, bool down) {
    WORD scan = number(about);
    bool again = down && (about >> 30 & 1);
    if (again) return;
    if (scan == SCAN_CONTROL) p->control = down;
    if (down && (scan == SCAN_F11 || (p->control && scan == SCAN_F))) change_size(p);
    else if (down && p->control) { if (scan == SCAN_Q) p->events.push_back({ CLOSE }); }
    else p->events.push_back({ down ? KEY_DOWN : KEY_UP, scan });
}

static void move(Pane *p, HRAWINPUT input) {
    RAWINPUT r;
    UINT size = sizeof r;
    if (GetRawInputData(input, RID_INPUT, &r, &size, sizeof r.header) == (UINT)-1 || r.header.dwType != RIM_TYPEMOUSE) return;
    const RAWMOUSE &m = r.data.mouse;
    LONG x = m.lLastX, y = m.lLastY;
    if (m.usFlags & MOUSE_MOVE_ABSOLUTE) {
        LONG to_x = MulDiv(x, GetSystemMetrics(SM_CXSCREEN), 65535), to_y = MulDiv(y, GetSystemMetrics(SM_CYSCREEN), 65535);
        x = p->at ? to_x - p->at_x : 0;
        y = p->at ? to_y - p->at_y : 0;
        p->at_x = to_x;
        p->at_y = to_y;
        p->at = true;
    }
    if (x || y) p->events.push_back({ MOUSE, 0, (float)x, (float)y });
}

static LRESULT CALLBACK heed(HWND window, UINT message, WPARAM a, LPARAM b) {
    Pane *p = (Pane *)GetWindowLongPtrW(window, GWLP_USERDATA);
    if (p) switch (message) {
        case WM_CLOSE: p->events.push_back({ CLOSE }); return 0;
        case WM_KEYDOWN: case WM_KEYUP: press(p, a, b, message == WM_KEYDOWN); return 0;
        // Alt with return changes the size too. The rest, like alt with F4, is up to Windows.
        case WM_SYSKEYDOWN:
            if (a == VK_RETURN && !(b >> 30 & 1)) { change_size(p); return 0; }
            break;
        case WM_SYSKEYUP: press(p, a, b, false); break;
        case WM_SYSCHAR: return 0;
        case WM_INPUT: move(p, (HRAWINPUT)b); break;
        // Two codes for each button: the even one is down.
        case WM_LBUTTONDOWN: p->events.push_back({ CLICK, 0 }); return 0;
        case WM_LBUTTONUP: p->events.push_back({ CLICK, 1 }); return 0;
        case WM_RBUTTONDOWN: p->events.push_back({ CLICK, 2 }); return 0;
        case WM_RBUTTONUP: p->events.push_back({ CLICK, 3 }); return 0;
        case WM_MBUTTONDOWN: p->events.push_back({ CLICK, 4 }); return 0;
        case WM_MBUTTONUP: p->events.push_back({ CLICK, 5 }); return 0;
        case WM_CHAR: if (a >= 32 && a != 127) p->events.push_back({ TYPED, (uint32_t)a }); return 0;
        case WM_MOUSEWHEEL: p->events.push_back({ SCROLL, 0, 0, GET_WHEEL_DELTA_WPARAM(a) / (float)WHEEL_DELTA * 15.0f }); return 0;
        case WM_SETFOCUS: p->focused = true; p->control = false; hold(p); return 0;
        case WM_KILLFOCUS: p->focused = false; hold(p); return 0;
        case WM_SETCURSOR:
            if (p->grabbed && p->focused && LOWORD(b) == HTCLIENT) { SetCursor(nullptr); return TRUE; }
            break;
        case WM_DISPLAYCHANGE: case WM_WINDOWPOSCHANGED: p->rate = 0; hold(p); break;
        case WM_ERASEBKGND: return 1;
    }
    return DefWindowProcW(window, message, a, b);
}

// The pixels of the main screen: the width in the upper half and the height in the lower one, or 0 when Windows does not tell.
extern "C" uint64_t ichor_screen_size() {
    DEVMODEW m = {};
    m.dmSize = sizeof m;
    return EnumDisplaySettingsW(nullptr, ENUM_CURRENT_SETTINGS, &m) ? (uint64_t)m.dmPelsWidth << 32 | m.dmPelsHeight : 0;
}

// Opens a window for pictures of that size, one pixel to one of the screen, or smaller where they do not fit. Null when Windows
// gives none.
extern "C" Pane *ichor_window_open(const char *title, uint64_t width, uint64_t height, uint64_t focus) {
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSEXW c = { sizeof c };
    c.lpfnWndProc = heed;
    c.hInstance = GetModuleHandleW(nullptr);
    c.hCursor = LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW);
    c.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH);
    c.lpszClassName = L"ichor";
    RegisterClassExW(&c);
    MONITORINFO m = { sizeof m };
    GetMonitorInfoW(MonitorFromPoint({ 0, 0 }, MONITOR_DEFAULTTOPRIMARY), &m);
    RECT edge = {};
    AdjustWindowRectExForDpi(&edge, WS_OVERLAPPEDWINDOW, FALSE, 0, GetDpiForSystem());
    LONG room_x = m.rcWork.right - m.rcWork.left, room_y = m.rcWork.bottom - m.rcWork.top, edge_x = edge.right - edge.left, edge_y = edge.bottom - edge.top;
    double part = 1;
    if (width * part > room_x - edge_x) part = (double)(room_x - edge_x) / width;
    if (height * part > room_y - edge_y) part = (double)(room_y - edge_y) / height;
    LONG w = (LONG)(width * part + 0.5) + edge_x, h = (LONG)(height * part + 0.5) + edge_y;
    Pane *p = new Pane;
    p->window = CreateWindowExW(0, L"ichor", wide(title).c_str(), WS_OVERLAPPEDWINDOW, m.rcWork.left + (room_x - w) / 2, m.rcWork.top + (room_y - h) / 2, w, h, nullptr, nullptr, c.hInstance, nullptr);
    if (!p->window) { delete p; return nullptr; }
    SetWindowLongPtrW(p->window, GWLP_USERDATA, (LONG_PTR)p);
    RAWINPUTDEVICE mouse = { 1, 2, 0, p->window };
    RegisterRawInputDevices(&mouse, 1, sizeof mouse);
    ShowWindow(p->window, focus ? SW_SHOW : SW_SHOWNOACTIVATE);
    if (focus) SetForegroundWindow(p->window);
    return p;
}

// Takes the next thing that happened. Returns 0 when that was all.
extern "C" int ichor_window_next(Pane *p, Event *out) {
    MSG m;
    if (p->events.empty()) while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); }
    if (p->events.empty()) return 0;
    *out = p->events.front();
    p->events.pop_front();
    return 1;
}

extern "C" void ichor_window_about(Pane *p, About *out) {
    if (p->rate == 0) {
        MONITORINFOEXW m;
        m.cbSize = sizeof m;
        DEVMODEW mode = {};
        mode.dmSize = sizeof mode;
        GetMonitorInfoW(MonitorFromWindow(p->window, MONITOR_DEFAULTTONEAREST), &m);
        // 0 and 1 stand for what the screen does by itself.
        p->rate = EnumDisplaySettingsW(m.szDevice, ENUM_CURRENT_SETTINGS, &mode) && mode.dmDisplayFrequency > 1 ? mode.dmDisplayFrequency : 60;
    }
    RECT r = {};
    GetClientRect(p->window, &r);
    *out = { GetModuleHandleW(nullptr), p->window, p->rate, (uint32_t)r.right, (uint32_t)r.bottom, p->focused, IsIconic(p->window) || !r.right || !r.bottom };
}

extern "C" void ichor_window_grab(Pane *p, uint64_t yes) {
    p->grabbed = yes;
    p->at = false;
    hold(p);
    SetCursor(yes ? nullptr : LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW));
}

extern "C" void ichor_window_fill(Pane *p, uint64_t yes) { if (p->full != (yes != 0)) change_size(p); }

// Gamepads. The library that reads them comes with Windows, and is loaded by its name so that the engine starts without it too.
static const uint64_t PADS = 4;
// Milliseconds until a place without a gamepad is asked again, which takes Windows long.
static const ULONGLONG ASKS_AGAIN = 1500;
struct Slot { ULONGLONG empty_until = 0, shakes_until = 0; };
static Slot slots[PADS];
static HMODULE xinput() {
    static HMODULE library = LoadLibraryExW(L"xinput1_4.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    return library;
}
static void shake(uint64_t i, WORD strong, WORD weak) {
    static auto set = (DWORD(WINAPI *)(DWORD, XINPUT_VIBRATION *))(xinput() ? (void *)GetProcAddress(xinput(), "XInputSetState") : nullptr);
    XINPUT_VIBRATION v = { strong, weak };
    if (set) set((DWORD)i, &v);
}

// Copies the state of a gamepad, which `Pad.of_xinput` reads. Returns 0 when there is none in that place.
extern "C" int ichor_pad_read(uint64_t i, XINPUT_STATE *out) {
    static auto get = (DWORD(WINAPI *)(DWORD, XINPUT_STATE *))(xinput() ? (void *)GetProcAddress(xinput(), "XInputGetState") : nullptr);
    ULONGLONG now = GetTickCount64();
    if (!get || i >= PADS || now < slots[i].empty_until) return 0;
    if (get((DWORD)i, out) != ERROR_SUCCESS) { slots[i] = { now + ASKS_AGAIN, 0 }; return 0; }
    if (slots[i].shakes_until && now >= slots[i].shakes_until) { slots[i].shakes_until = 0; shake(i, 0, 0); }
    return 1;
}

// Shakes a gamepad until that many milliseconds are over. `ichor_pad_read` ends it.
extern "C" void ichor_pad_rumble(uint64_t i, uint64_t strong, uint64_t milliseconds) {
    if (i >= PADS || !milliseconds) return;
    slots[i].shakes_until = GetTickCount64() + milliseconds;
    shake(i, (WORD)strong, (WORD)(strong * 3 / 4));
}

extern "C" void ichor_window_close(Pane *p) {
    for (uint64_t i = 0; i < PADS; i++) if (slots[i].shakes_until) shake(i, 0, 0);
    ClipCursor(nullptr);
    SetWindowLongPtrW(p->window, GWLP_USERDATA, 0);
    DestroyWindow(p->window);
    delete p;
}
