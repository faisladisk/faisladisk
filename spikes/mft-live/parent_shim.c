/* FaislaDisk parent pipe+launch shim — Sprint 7 Lane 1 draft.
 *
 * Why a shim: two Win32 structs Blood 0.0.25 cannot fill without
 * std.Unsafe — SECURITY_ATTRIBUTES (pointer to a security descriptor)
 * for CreateNamedPipeW, and SHELLEXECUTEINFOW (pointers to caller
 * buffers) for ShellExecuteExW. Blood passes flat values; this file
 * owns both structs. Same pattern as spikes/mft-helper/helper_shim.c,
 * extended so the per-user pipe DACL is built inside the only pipe-
 * creation entry point — a call site cannot forget it as NULL
 * (docs/MFT_HELPER.md §2 step 1: default DACL is NOT acceptable).
 *
 * Pipe DACL: SDDL "D:P(A;;GA;;;OW)" — protected DACL granting generic
 * all to the owner only. The elevated helper runs as the same user
 * with an admin token, so it is admitted; no other user is. The
 * descriptor is freed with LocalFree after CreateNamedPipeW copies it.
 *
 * Launch: ShellExecuteExW verb "runas", SEE_MASK_NOCLOSEPROCESS, then
 * GetProcessId(hProcess) so the parent can cross-check
 * GetNamedPipeClientProcessId (nonce alone is not authentication).
 * Process handle closed before return; parent never waits on or
 * terminates the elevated helper — cancellation is closing the pipe.
 *
 * Off-Windows branch: stubs returning failure sentinels so Linux/macOS
 * dev builds link. Call sites are dominated by std.os.windows(); the
 * stubs must never run.
 *
 * STATUS: UNCOMPILED-ON-WINDOWS. Prove in windows-2022 CI (link
 * kernel32/shell32/advapi32/bcrypt, SDDL conversion, UAC-decline
 * ERROR_CANCELLED) then on Zefi's N4200 before integration.
 * Own clean-room code, MIT. */

#include <stdint.h>

#ifdef _WIN32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <sddl.h>

/* Returns TRUE and sets *pipe_handle on creation; FALSE + *win32_error
 * otherwise. FILE_FLAG_FIRST_PIPE_INSTANCE is in open_mode from Blood:
 * creation fails if the name already exists (squat-proof). */
int fd_create_parent_pipe(const uint16_t *name, uint32_t open_mode,
                          uint32_t pipe_mode, uint32_t max_instances,
                          uint32_t out_buffer, uint32_t in_buffer,
                          uint64_t *pipe_handle, uint32_t *win32_error) {
    PSECURITY_DESCRIPTOR descriptor = NULL;
    if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(
            L"D:P(A;;GA;;;OW)", SDDL_REVISION_1, &descriptor, NULL)) {
        *win32_error = (uint32_t)GetLastError();
        return 0;
    }
    SECURITY_ATTRIBUTES attrs;
    ZeroMemory(&attrs, sizeof(attrs));
    attrs.nLength = sizeof(attrs);
    attrs.lpSecurityDescriptor = descriptor;
    attrs.bInheritHandle = FALSE;

    HANDLE pipe = CreateNamedPipeW((LPCWSTR)name, open_mode, pipe_mode,
                                   max_instances, out_buffer, in_buffer,
                                   0 /* default timeout */, &attrs);
    DWORD error = GetLastError();
    LocalFree(descriptor);
    if (pipe == INVALID_HANDLE_VALUE) {
        *win32_error = (uint32_t)error;
        return 0;
    }
    *pipe_handle = (uint64_t)(uintptr_t)pipe;
    *win32_error = 0;
    return 1;
}

/* Returns TRUE and sets *helper_pid on launch; FALSE and sets
 * *win32_error otherwise (ERROR_CANCELLED = 1223 on UAC decline). */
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
        /* No process handle: parent cannot PID-check the pipe client,
         * so treat as failure rather than trust the pipe. */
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

#else /* !_WIN32 — stubs, never expected to run (guard-dominated calls) */

int fd_create_parent_pipe(const uint16_t *name, uint32_t open_mode,
                          uint32_t pipe_mode, uint32_t max_instances,
                          uint32_t out_buffer, uint32_t in_buffer,
                          uint64_t *pipe_handle, uint32_t *win32_error) {
    (void)name; (void)open_mode; (void)pipe_mode; (void)max_instances;
    (void)out_buffer; (void)in_buffer;
    *pipe_handle = ~(uint64_t)0;
    *win32_error = 120u; /* ERROR_CALL_NOT_IMPLEMENTED-shaped sentinel */
    return 0;
}

int fd_shell_execute_runas(const uint16_t *file, const uint16_t *parameters,
                           uint32_t *helper_pid, uint32_t *win32_error) {
    (void)file;
    (void)parameters;
    *helper_pid = 0;
    *win32_error = 120u;
    return 0;
}

/* Kernel32/bcrypt sentinels so Linux/macOS dev builds link
 * (guard-dominated call sites; never expected to run). */
int ConnectNamedPipe(void *h, void *v) { (void)h; (void)v; return 0; }
int DisconnectNamedPipe(void *h) { (void)h; return 0; }
int GetNamedPipeClientProcessId(void *h, uint32_t *pid) {
    (void)h;
    if (pid) *pid = 0;
    return 0;
}
void *CreateEventW(void *s, int manual, int initial, const uint16_t *name) {
    (void)s; (void)manual; (void)initial; (void)name;
    return (void *)(intptr_t)-1;
}
uint32_t WaitForSingleObject(void *h, uint32_t ms) {
    (void)h; (void)ms;
    return 0xFFFFFFFFu; /* WAIT_FAILED */
}
int GetOverlappedResult(void *h, void *o, uint32_t *bytes, int wait) {
    (void)h; (void)o; (void)wait;
    if (bytes) *bytes = 0;
    return 0;
}
int CancelIoEx(void *h, void *o) { (void)h; (void)o; return 0; }
int ReadFile(void *h, void *b, uint32_t n, uint32_t *r, void *v) {
    (void)h; (void)b; (void)n; (void)v;
    if (r) *r = 0;
    return 0;
}
int CloseHandle(void *h) { (void)h; return 0; }
uint32_t GetLastError(void) { return 120u; }
uint64_t GetTickCount64(void) { return 0; }
uint32_t GetModuleFileNameW(void *module, uint16_t *buf, uint32_t size) {
    (void)module; (void)buf; (void)size;
    return 0;
}
int BCryptGenRandom(void *algorithm, uint8_t *buf, uint32_t bytes,
                    uint32_t flags) {
    (void)algorithm; (void)buf; (void)bytes; (void)flags;
    return (int)0xC0000001; /* STATUS_UNSUCCESSFUL-shaped sentinel */
}

#endif
