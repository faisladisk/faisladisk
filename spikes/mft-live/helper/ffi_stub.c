/* FaislaDisk mft-live kernel32 FFI stub — Linux/macOS ONLY.
 * Same pattern as app/ffi_stub.c (docs/WIN_FFI_PATH.md): Blood 0.0.25
 * has no conditional compilation, so off-Windows this file provides
 * sentinel definitions and dev builds link. Every call site in the
 * shipping helper is dominated by `if std.os.windows()`; if a guard
 * bug ever called one, the sentinel surfaces as a stage error
 * (invalid handle / FALSE), never as fabricated disk bytes.
 * Own clean-room code, MIT. */

#include <stdint.h>

#define FAISLADISK_STUB_ERROR 120u /* ERROR_CALL_NOT_IMPLEMENTED shape */

void *CreateFileW(const uint16_t *path, uint32_t access, uint32_t share,
                  void *security_attrs, uint32_t disposition,
                  uint32_t flags, void *template_file) {
    (void)path; (void)access; (void)share; (void)security_attrs;
    (void)disposition; (void)flags; (void)template_file;
    return (void *)(intptr_t)-1; /* INVALID_HANDLE_VALUE */
}

int CloseHandle(void *handle) {
    (void)handle;
    return 0;
}

uint32_t GetLastError(void) {
    return FAISLADISK_STUB_ERROR;
}

uint32_t GetCurrentProcessId(void) {
    return 0;
}

uint64_t GetTickCount64(void) {
    return 0;
}

int DeviceIoControl(void *handle, uint32_t code, void *in_buf,
                    uint32_t in_size, void *out_buf, uint32_t out_size,
                    uint32_t *bytes_returned, void *overlapped) {
    (void)handle; (void)code; (void)in_buf; (void)in_size;
    (void)out_buf; (void)out_size; (void)overlapped;
    if (bytes_returned) *bytes_returned = 0;
    return 0;
}

int SetFilePointerEx(void *handle, int64_t distance, int64_t *new_pos,
                     uint32_t method) {
    (void)handle; (void)distance; (void)method;
    if (new_pos) *new_pos = 0;
    return 0;
}

int ReadFile(void *handle, void *buffer, uint32_t bytes_to_read,
             uint32_t *bytes_read, void *overlapped) {
    (void)handle; (void)buffer; (void)bytes_to_read; (void)overlapped;
    if (bytes_read) *bytes_read = 0;
    return 0;
}

int WriteFile(void *handle, const void *buffer, uint32_t bytes_to_write,
              uint32_t *bytes_written, void *overlapped) {
    (void)handle; (void)buffer; (void)bytes_to_write; (void)overlapped;
    if (bytes_written) *bytes_written = 0;
    return 0;
}
