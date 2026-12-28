/* FaislaDisk kernel32 FFI stub — Linux/macOS ONLY (docs/WIN_FFI_PATH.md).
 *
 * Blood 0.0.25 has no conditional compilation. The app is a single
 * package: on Windows the five symbols below link from real kernel32
 * (package.blood windows: Link { libs: ["kernel32"] }); on Linux/macOS
 * this file is compiled instead (linux/macos c_sources) so dev builds
 * link. Every extern call site is dominated by `if std.os.windows()`,
 * so these definitions are never expected to run — release builds on
 * Linux eliminate the Windows branch entirely. If a guard bug ever did
 * call one, the sentinel surfaces as a scan error (invalid handle /
 * FALSE), never as fabricated data. Own clean-room code, MIT. */

#include <stdint.h>

/* ERROR_CALL_NOT_IMPLEMENTED-shaped sentinel for GetLastError. */
#define FAISLADISK_STUB_ERROR 120u

/* CreateFileW -> INVALID_HANDLE_VALUE (-1). */
void *CreateFileW(const uint16_t *path, uint32_t access, uint32_t share,
                  void *security_attrs, uint32_t disposition,
                  uint32_t flags, void *template_file) {
    (void)path; (void)access; (void)share; (void)security_attrs;
    (void)disposition; (void)flags; (void)template_file;
    return (void *)(intptr_t)-1;
}

/* CloseHandle -> FALSE. */
int CloseHandle(void *handle) {
    (void)handle;
    return 0;
}

uint32_t GetLastError(void) {
    return FAISLADISK_STUB_ERROR;
}

uint64_t GetTickCount64(void) {
    return 0;
}

/* GetFileInformationByHandleEx -> FALSE. */
int GetFileInformationByHandleEx(void *handle, int info_class,
                                 void *buffer, uint32_t buffer_size) {
    (void)handle; (void)info_class; (void)buffer; (void)buffer_size;
    return 0;
}
