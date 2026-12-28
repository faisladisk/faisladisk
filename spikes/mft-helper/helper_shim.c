/* FaislaDisk elevated-helper launch shim — Sprint 6 Lane 2 draft.
 *
 * Why a shim: ShellExecuteExW takes SHELLEXECUTEINFOW, a struct full of
 * pointers to caller buffers. Blood 0.0.25 cannot put a Vec<u16> address
 * into a @repr(C) field without std.Unsafe, so the struct lives here and
 * Blood passes flat @ptr UTF-16 strings (docs/MFT_HELPER.md §2).
 *
 * Windows branch: real ShellExecuteExW with verb "runas" and
 * SEE_MASK_NOCLOSEPROCESS, then GetProcessId(hProcess) so the parent can
 * cross-check GetNamedPipeClientProcessId against the PID it launched
 * (nonce alone is not authentication — command lines are same-user
 * visible). The process handle is closed before returning; the parent
 * never waits on / terminates the elevated helper (it cannot anyway —
 * cancellation is closing the pipe, docs §2 step 6).
 *
 * Off-Windows branch: stub returning FALSE + ERROR_CALL_NOT_IMPLEMENTED,
 * same pattern as app/ffi_stub.c, so Linux/macOS dev builds link. Call
 * sites are dominated by std.os.windows(); the stub must never run.
 *
 * STATUS: UNCOMPILED-ON-WINDOWS. The _WIN32 branch is written against
 * documented shellapi.h layout and must be proven in windows-2022 CI
 * (link shell32, UAC-decline ERROR_CANCELLED path) before integration.
 * Own clean-room code, MIT. */

#include <stdint.h>

#ifdef _WIN32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>

/* Returns TRUE and sets *helper_pid on launch; FALSE and sets
 * *win32_error otherwise (ERROR_CANCELLED = 1223 when the user declines
 * UAC — parent falls back to walk, no retry). */
int fd_shell_execute_runas(const uint16_t *file, const uint16_t *parameters,
                           uint32_t *helper_pid, uint32_t *win32_error) {
    SHELLEXECUTEINFOW info;
    ZeroMemory(&info, sizeof(info));
    info.cbSize = sizeof(info);
    info.fMask = SEE_MASK_NOCLOSEPROCESS;
    info.hwnd = NULL;
    info.lpVerb = L"runas";
    info.lpFile = (LPCWSTR)file;
    info.lpParameters = (LPCWSTR)parameters;
    info.lpDirectory = NULL;
    info.nShow = SW_HIDE;

    if (!ShellExecuteExW(&info)) {
        *win32_error = (uint32_t)GetLastError();
        return 0;
    }
    if (info.hProcess == NULL) {
        /* Launched but no process handle: parent cannot PID-check the
         * pipe client, so treat as failure rather than trust the pipe. */
        *win32_error = ERROR_INVALID_HANDLE;
        return 0;
    }
    *helper_pid = (uint32_t)GetProcessId(info.hProcess);
    CloseHandle(info.hProcess);
    if (*helper_pid == 0) {
        *win32_error = (uint32_t)GetLastError();
        return 0;
    }
    *win32_error = 0;
    return 1;
}

#else /* !_WIN32 — stub, never expected to run (guard-dominated calls) */

int fd_shell_execute_runas(const uint16_t *file, const uint16_t *parameters,
                           uint32_t *helper_pid, uint32_t *win32_error) {
    (void)file;
    (void)parameters;
    *helper_pid = 0;
    *win32_error = 120u; /* ERROR_CALL_NOT_IMPLEMENTED-shaped sentinel */
    return 0;
}

/* Kernel32 sentinels so Linux/macOS dev builds link (guard-dominated
 * call sites; never expected to run). Same contract as app/ffi_stub.c:
 * invalid handle / FALSE / ERROR_CALL_NOT_IMPLEMENTED. */
void *CreateFileW(const uint16_t *a, uint32_t b, uint32_t c, void *d,
                  uint32_t e, uint32_t f, void *g) {
    (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g;
    return (void *)(intptr_t)-1;
}
int CloseHandle(void *h) { (void)h; return 0; }
uint32_t GetLastError(void) { return 120u; }
uint32_t GetCurrentProcessId(void) { return 0; }
int DeviceIoControl(void *h, uint32_t c, void *i, uint32_t is, void *o,
                    uint32_t os, uint32_t *r, void *v) {
    (void)h; (void)c; (void)i; (void)is; (void)o; (void)os; (void)v;
    if (r) *r = 0;
    return 0;
}
int SetFilePointerEx(void *h, int64_t d, int64_t *n, uint32_t m) {
    (void)h; (void)d; (void)m;
    if (n) *n = 0;
    return 0;
}
int ReadFile(void *h, void *b, uint32_t n, uint32_t *r, void *v) {
    (void)h; (void)b; (void)n; (void)v;
    if (r) *r = 0;
    return 0;
}
int WriteFile(void *h, const void *b, uint32_t n, uint32_t *w, void *v) {
    (void)h; (void)b; (void)n; (void)v;
    if (w) *w = 0;
    return 0;
}
void *CreateNamedPipeW(const uint16_t *n, uint32_t o, uint32_t m, uint32_t i,
                       uint32_t ob, uint32_t ib, uint32_t t, void *s) {
    (void)n; (void)o; (void)m; (void)i; (void)ob; (void)ib; (void)t; (void)s;
    return (void *)(intptr_t)-1;
}
int ConnectNamedPipe(void *h, void *v) { (void)h; (void)v; return 0; }
int DisconnectNamedPipe(void *h) { (void)h; return 0; }
int GetNamedPipeClientProcessId(void *h, uint32_t *pid) {
    (void)h;
    if (pid) *pid = 0;
    return 0;
}

#endif
