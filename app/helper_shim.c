/* FaislaDisk elevated-helper shim — Sprint 7 integration Lane C.
 *
 * Merged from spikes/mft-live/parent_shim.c (pipe creation with DACL,
 * runas launch) and spikes/mft-helper/helper_shim.c (runas launch,
 * kernel32 sentinels), plus the bounded overlapped connect/read the
 * mft-live spike left as an open executor item.
 *
 * Why a shim: Win32 structs Blood 0.0.25 cannot fill without
 * std.Unsafe — SECURITY_ATTRIBUTES (pointer to a security descriptor)
 * for CreateNamedPipeW, SHELLEXECUTEINFOW (pointers to caller
 * buffers) for ShellExecuteExW, and OVERLAPPED (event handle field)
 * for overlapped pipe I/O. Blood passes flat values; this file owns
 * all three structs.
 *
 * Pipe DACL: SDDL "D:P(A;;GA;;;OW)" — protected DACL granting generic
 * all to the owner only, built inside the only pipe-creation entry
 * point so a call site cannot forget it as NULL (docs/MFT_HELPER.md
 * §2 step 1: default DACL is NOT acceptable). The elevated helper
 * runs as the same user with an admin token, so it is admitted; no
 * other user is. The descriptor is freed with LocalFree after
 * CreateNamedPipeW copies it.
 *
 * Launch: ShellExecuteExW verb "runas", SEE_MASK_NOCLOSEPROCESS, then
 * GetProcessId(hProcess) so the parent can cross-check
 * GetNamedPipeClientProcessId (nonce alone is not authentication).
 * Process handle closed before return; the parent never waits on or
 * terminates the elevated helper — cancellation is closing the pipe.
 *
 * Bounded overlapped connect/read: each call creates a manual-reset
 * event, issues the overlapped operation, and waits at most
 * timeout_ms. On timeout it CancelIoEx's the operation and drains it
 * with GetOverlappedResult(wait=TRUE) before returning, so the
 * OVERLAPPED struct and the caller's buffer are never touched after
 * return. timeout_ms is clamped away from INFINITE: the parent must
 * never block unboundedly on a process it cannot kill. There is no
 * mid-wait cancel — the Blood API carries no cancel token; the
 * watchdog budget is the bound. Return: 1 completed, 0 timeout,
 * -1 failure (*win32_error set; ERROR_PIPE_CONNECTED folds into
 * connect success, ERROR_BROKEN_PIPE is helper EOF).
 *
 * Off-Windows branch: fd_* stubs plus kernel32/bcrypt sentinels (the
 * union of both spike shims and app/ffi_stub.c, so this file can be
 * the single common c_source and ffi_stub.c retired at integration)
 * returning failure sentinels so Linux/macOS dev builds link. Every
 * call site is dominated by std.os.windows(); the stubs must never
 * run. If one ever did, the sentinel surfaces as a fallback to walk
 * (invalid handle / FALSE), never as fabricated data.
 *
 * STATUS: UNCOMPILED-ON-WINDOWS. Prove in windows-2022 CI (link
 * kernel32/shell32/advapi32/bcrypt, SDDL conversion, overlapped
 * connect/read, UAC-decline ERROR_CANCELLED) then on Zefi's N4200.
 * Own clean-room code, MIT. */

#include <stdint.h>

#ifdef _WIN32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <sddl.h>

/* Returns 1 and sets *pipe_handle on creation; 0 + *win32_error
 * otherwise. FILE_FLAG_FIRST_PIPE_INSTANCE is in open_mode from
 * Blood: creation fails if the name already exists (squat-proof). */
int fd_create_parent_pipe(const uint16_t *name, uint32_t open_mode,
                          uint32_t pipe_mode, uint32_t max_instances,
                          uint32_t out_buffer, uint32_t in_buffer,
                          uint64_t *pipe_handle, uint32_t *win32_error) {
    if (name == NULL || pipe_handle == NULL || win32_error == NULL) {
        return 0;
    }
    *pipe_handle = ~(uint64_t)0;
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

/* Returns 1 and sets *helper_pid on launch; 0 and sets *win32_error
 * otherwise (ERROR_CANCELLED = 1223 on UAC decline). */
int fd_shell_execute_runas(const uint16_t *file, const uint16_t *parameters,
                           uint32_t *helper_pid, uint32_t *win32_error) {
    if (file == NULL || parameters == NULL || helper_pid == NULL ||
        win32_error == NULL) {
        return 0;
    }
    *helper_pid = 0;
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
         * so treat as failure rather than trust the pipe. The helper
         * may still be starting; it will fail to connect usefully
         * once the parent closes the pipe, and exits. */
        *win32_error = ERROR_INVALID_HANDLE;
        return 0;
    }
    *helper_pid = (uint32_t)GetProcessId(info.hProcess);
    DWORD pid_error = GetLastError();
    CloseHandle(info.hProcess);
    if (*helper_pid == 0) {
        *win32_error = (uint32_t)pid_error;
        return 0;
    }
    *win32_error = 0;
    return 1;
}

/* Wait for one overlapped operation, bounded. On timeout or wait
 * failure: cancel and drain before returning so the OVERLAPPED and
 * any caller buffer are dead. Returns 1 completed (*bytes set),
 * 0 timeout, -1 failure (*win32_error set). */
static int fd_wait_overlapped(HANDLE pipe, OVERLAPPED *ov,
                              uint32_t timeout_ms, DWORD *bytes,
                              uint32_t *win32_error) {
    if (timeout_ms == INFINITE) {
        timeout_ms = 30000u; /* never unbounded; Blood passes <= 30000 */
    }
    DWORD wait = WaitForSingleObject(ov->hEvent, (DWORD)timeout_ms);
    if (wait == WAIT_OBJECT_0) {
        if (GetOverlappedResult(pipe, ov, bytes, FALSE)) {
            *win32_error = 0;
            return 1;
        }
        *win32_error = (uint32_t)GetLastError();
        return -1;
    }
    DWORD wait_error = (wait == WAIT_TIMEOUT)
                           ? (DWORD)WAIT_TIMEOUT
                           : GetLastError();
    /* Cancel and drain: GetOverlappedResult(wait=TRUE) returns only
     * once the operation is fully complete/aborted, after which the
     * kernel no longer references ov or the caller's buffer. */
    CancelIoEx(pipe, ov);
    DWORD drained = 0;
    (void)GetOverlappedResult(pipe, ov, &drained, TRUE);
    *bytes = 0;
    *win32_error = (uint32_t)wait_error;
    return (wait == WAIT_TIMEOUT) ? 0 : -1;
}

static int fd_overlapped_event(OVERLAPPED *ov, uint32_t *win32_error) {
    ZeroMemory(ov, sizeof(*ov));
    ov->hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (ov->hEvent == NULL) {
        *win32_error = (uint32_t)GetLastError();
        return 0;
    }
    return 1;
}

/* Bounded overlapped ConnectNamedPipe. ERROR_PIPE_CONNECTED (helper
 * connected before ConnectNamedPipe was issued) is success. */
int fd_pipe_connect_overlapped(uint64_t pipe_handle, uint32_t helper_pid,
                               uint32_t timeout_ms,
                               uint32_t *win32_error) {
    if (win32_error == NULL) {
        return -1;
    }
    if (timeout_ms == 0) {
        *win32_error = WAIT_TIMEOUT;
        return 0;
    }
    if (timeout_ms == INFINITE) {
        timeout_ms = 30000u;
    }
    HANDLE pipe = (HANDLE)(uintptr_t)pipe_handle;
    OVERLAPPED ov;
    if (!fd_overlapped_event(&ov, win32_error)) {
        return -1;
    }
    int result;
    if (ConnectNamedPipe(pipe, &ov)) {
        *win32_error = 0;
        result = 1;
    } else {
        DWORD error = GetLastError();
        if (error == ERROR_PIPE_CONNECTED) {
            *win32_error = 0;
            result = 1;
        } else if (error == ERROR_IO_PENDING) {
            /* Wait on connect completion OR helper exit: a helper that
             * dies before connecting (bad argv, AV kill) must fail the
             * parent fast, not burn the full 30 s watchdog. OpenProcess
             * may fail (already exited / access) — then plain wait. */
            HANDLE helper = helper_pid
                ? OpenProcess(SYNCHRONIZE, FALSE, (DWORD)helper_pid)
                : NULL;
            if (helper == NULL) {
                DWORD bytes = 0;
                result = fd_wait_overlapped(pipe, &ov, timeout_ms, &bytes,
                                            win32_error);
            } else {
                HANDLE waits[2] = {ov.hEvent, helper};
                DWORD wait = WaitForMultipleObjects(2, waits, FALSE,
                                                    (DWORD)timeout_ms);
                if (wait == WAIT_OBJECT_0) {
                    DWORD bytes = 0;
                    if (GetOverlappedResult(pipe, &ov, &bytes, FALSE)) {
                        *win32_error = 0;
                        result = 1;
                    } else {
                        *win32_error = (uint32_t)GetLastError();
                        result = -1;
                    }
                } else {
                    DWORD wait_error = (wait == WAIT_TIMEOUT)
                                           ? (DWORD)WAIT_TIMEOUT
                                           : (wait == WAIT_OBJECT_0 + 1)
                                                 ? (DWORD)ERROR_BROKEN_PIPE
                                                 : GetLastError();
                    CancelIoEx(pipe, &ov);
                    DWORD drained = 0;
                    (void)GetOverlappedResult(pipe, &ov, &drained, TRUE);
                    *win32_error = (uint32_t)wait_error;
                    result = (wait == WAIT_TIMEOUT) ? 0 : -1;
                }
                CloseHandle(helper);
            }
        } else {
            *win32_error = (uint32_t)error;
            result = -1;
        }
    }
    CloseHandle(ov.hEvent);
    return result;
}

/* Bounded overlapped ReadFile on the pipe. A completed zero-byte
 * read is reported as ERROR_BROKEN_PIPE failure (helper EOF), never
 * as a successful empty read the caller might loop on. */
int fd_pipe_read_overlapped(uint64_t pipe_handle, uint8_t *buf,
                            uint32_t bytes_to_read, uint32_t timeout_ms,
                            uint32_t *bytes_read, uint32_t *win32_error) {
    if (buf == NULL || bytes_read == NULL || win32_error == NULL) {
        return -1;
    }
    *bytes_read = 0;
    if (timeout_ms == 0) {
        *win32_error = WAIT_TIMEOUT;
        return 0;
    }
    HANDLE pipe = (HANDLE)(uintptr_t)pipe_handle;
    OVERLAPPED ov;
    if (!fd_overlapped_event(&ov, win32_error)) {
        return -1;
    }
    DWORD read = 0;
    int result;
    if (ReadFile(pipe, buf, (DWORD)bytes_to_read, &read, &ov)) {
        if (read == 0) {
            *win32_error = ERROR_BROKEN_PIPE;
            result = -1;
        } else {
            *bytes_read = (uint32_t)read;
            *win32_error = 0;
            result = 1;
        }
    } else {
        DWORD error = GetLastError();
        if (error == ERROR_IO_PENDING) {
            result = fd_wait_overlapped(pipe, &ov, timeout_ms, &read,
                                        win32_error);
            if (result == 1) {
                if (read == 0) {
                    *win32_error = ERROR_BROKEN_PIPE;
                    result = -1;
                } else {
                    *bytes_read = (uint32_t)read;
                }
            }
        } else {
            *win32_error = (uint32_t)error;
            result = -1;
        }
    }
    CloseHandle(ov.hEvent);
    return result;
}

#else /* !_WIN32 — stubs, never expected to run (guard-dominated calls) */

#define FD_STUB_ERROR 120u /* ERROR_CALL_NOT_IMPLEMENTED-shaped */

int fd_create_parent_pipe(const uint16_t *name, uint32_t open_mode,
                          uint32_t pipe_mode, uint32_t max_instances,
                          uint32_t out_buffer, uint32_t in_buffer,
                          uint64_t *pipe_handle, uint32_t *win32_error) {
    (void)name; (void)open_mode; (void)pipe_mode; (void)max_instances;
    (void)out_buffer; (void)in_buffer;
    if (pipe_handle) *pipe_handle = ~(uint64_t)0;
    if (win32_error) *win32_error = FD_STUB_ERROR;
    return 0;
}

int fd_shell_execute_runas(const uint16_t *file, const uint16_t *parameters,
                           uint32_t *helper_pid, uint32_t *win32_error) {
    (void)file;
    (void)parameters;
    if (helper_pid) *helper_pid = 0;
    if (win32_error) *win32_error = FD_STUB_ERROR;
    return 0;
}

int fd_pipe_connect_overlapped(uint64_t pipe_handle, uint32_t helper_pid,
                               uint32_t timeout_ms,
                               uint32_t *win32_error) {
    (void)pipe_handle;
    (void)helper_pid;
    (void)timeout_ms;
    if (win32_error) *win32_error = FD_STUB_ERROR;
    return -1;
}

int fd_pipe_read_overlapped(uint64_t pipe_handle, uint8_t *buf,
                            uint32_t bytes_to_read, uint32_t timeout_ms,
                            uint32_t *bytes_read, uint32_t *win32_error) {
    (void)pipe_handle; (void)buf; (void)bytes_to_read; (void)timeout_ms;
    if (bytes_read) *bytes_read = 0;
    if (win32_error) *win32_error = FD_STUB_ERROR;
    return -1;
}

/* Kernel32/bcrypt sentinels so Linux/macOS dev builds link
 * (guard-dominated call sites; never expected to run). Union of the
 * parent/helper spike shims and app/ffi_stub.c: winffi enumeration,
 * parent volume/pipe lookup, and the elevated-helper surface. */
void *CreateFileW(const uint16_t *a, uint32_t b, uint32_t c, void *d,
                  uint32_t e, uint32_t f, void *g) {
    (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g;
    return (void *)(intptr_t)-1;
}
int CloseHandle(void *h) { (void)h; return 0; }
uint32_t GetLastError(void) { return FD_STUB_ERROR; }
uint64_t GetTickCount64(void) { return 0; }
uint32_t GetCurrentProcessId(void) { return 0; }
int GetFileInformationByHandleEx(void *handle, int info_class,
                                 void *buffer, uint32_t buffer_size) {
    (void)handle; (void)info_class; (void)buffer; (void)buffer_size;
    return 0;
}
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
uint32_t GetModuleFileNameW(void *module, uint16_t *buf, uint32_t size) {
    (void)module; (void)buf; (void)size;
    return 0;
}
int GetVolumePathNameW(const uint16_t *path, uint16_t *buf, uint32_t size) {
    (void)path; (void)buf; (void)size;
    return 0;
}
int GetVolumeNameForVolumeMountPointW(const uint16_t *mount, uint16_t *buf,
                                      uint32_t size) {
    (void)mount; (void)buf; (void)size;
    return 0;
}
int BCryptGenRandom(void *algorithm, uint8_t *buf, uint32_t bytes,
                    uint32_t flags) {
    (void)algorithm; (void)buf; (void)bytes; (void)flags;
    return (int)0xC0000001; /* STATUS_UNSUCCESSFUL-shaped sentinel */
}
/* Doctor FFI sentinels (Sprint 7): unknown, never fabricated facts. */
int IsProcessorFeaturePresent(uint32_t feature) {
    (void)feature;
    return 0;
}
int IsUserAnAdmin(void) { return 0; }
uint32_t GetDriveTypeW(const uint16_t *root) {
    (void)root;
    return 0; /* DRIVE_UNKNOWN */
}
int GetVolumeInformationW(const uint16_t *root, uint16_t *vol, uint32_t vol_sz,
                          uint32_t *serial, uint32_t *max_comp,
                          uint32_t *flags, uint16_t *fs, uint32_t fs_sz) {
    (void)root; (void)vol; (void)vol_sz; (void)serial; (void)max_comp;
    (void)flags; (void)fs; (void)fs_sz;
    return 0;
}
int GetDiskFreeSpaceExW(const uint16_t *root, uint64_t *free_avail,
                        uint64_t *total, uint64_t *total_free) {
    (void)root;
    if (free_avail) *free_avail = 0;
    if (total) *total = 0;
    if (total_free) *total_free = 0;
    return 0;
}

#endif
