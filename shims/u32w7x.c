/* Windows 7 stand-in for user32.dll (import name: u32w7x.dll).
   Covers the Win8+/Win10+ user32 imports of cua-driver:
     CreateSyntheticPointerDevice      (Win10 1809)  -> NULL, driver falls
     DestroySyntheticPointerDevice     (Win10 1809)     back to SendInput
     InjectSyntheticPointerInput       (Win10 1809)     (SetCursorPos/
     GetDpiForSystem                   (Win10 1607)  -> 96   keybd_event /
     GetDpiForWindow                   (Win10 1607)  -> 96   SendInput path)
     UpdateLayeredWindowIndirect       (Win8)        -> FALSE (overlay fails,
                                                       driver degrades to no
                                                       overlay - by design)
   Every stub first tries the SAME export in the real USER32 (runtime
   capability check), so the shim behaves identically on Win10/11.
   All other exports forward to USER32 via the .def. */
#include <windows.h>

typedef HANDLE HSYNTHETICPOINTERDEVICE;

typedef VOID   (WINAPI *PFN_DestroySyntheticPointerDevice)(HANDLE);
typedef BOOL   (WINAPI *PFN_InjectSyntheticPointerInput)(HANDLE, const VOID *);
typedef UINT   (WINAPI *PFN_GetDpi_t)(void);
typedef UINT   (WINAPI *PFN_GetDpiWindow_t)(HWND);
typedef BOOL   (WINAPI *PFN_ULWI)(HWND, const VOID *);

static FARPROC real_user32_fn(const char *name)
{
    static HMODULE u32;
    if (!u32)
        u32 = GetModuleHandleW(L"user32.dll");
    return u32 ? GetProcAddress(u32, name) : NULL;
}

HSYNTHETICPOINTERDEVICE WINAPI CreateSyntheticPointerDevice_7(
    UINT pointerType, VOID *loader, VOID *rim)
{
    static FARPROC real;
    if (!real)
        real = real_user32_fn("CreateSyntheticPointerDevice");
    if (real)
        return ((HSYNTHETICPOINTERDEVICE (WINAPI *)(UINT, VOID *, VOID *))real)(
            pointerType, loader, rim);
    return NULL;  /* Win7: not supported; caller uses the SendInput path */
}

VOID WINAPI DestroySyntheticPointerDevice_7(HANDLE device)
{
    static PFN_DestroySyntheticPointerDevice real;
    if (!real)
        real = (PFN_DestroySyntheticPointerDevice)real_user32_fn(
            "DestroySyntheticPointerDevice");
    if (real)
        real(device);
    /* Win7: nothing to destroy */
}

BOOL WINAPI InjectSyntheticPointerInput_7(HANDLE device, const VOID *frame)
{
    static PFN_InjectSyntheticPointerInput real;
    if (!real)
        real = (PFN_InjectSyntheticPointerInput)real_user32_fn(
            "InjectSyntheticPointerInput");
    if (real)
        return real(device, frame);
    return FALSE;  /* Win7: not supported */
}

UINT WINAPI GetDpiForSystem_7(void)
{
    static PFN_GetDpi_t real;
    if (!real)
        real = (PFN_GetDpi_t)real_user32_fn("GetDpiForSystem");
    if (real)
        return real();
    return 96;  /* Win7: system DPI is effectively 96 for scaled-aware apps */
}

UINT WINAPI GetDpiForWindow_7(HWND hwnd)
{
    static PFN_GetDpiWindow_t real;
    if (!real)
        real = (PFN_GetDpiWindow_t)real_user32_fn("GetDpiForWindow");
    if (real)
        return real(hwnd);
    return 96;
}

BOOL WINAPI UpdateLayeredWindowIndirect_7(HWND hwnd, const VOID *info)
{
    static PFN_ULWI real;
    if (!real)
        real = (PFN_ULWI)real_user32_fn("UpdateLayeredWindowIndirect");
    if (real)
        return real(hwnd, info);
    return FALSE;  /* Win7: no overlay; driver degrades to no-overlay mode */
}

/* remaining exports are .def forwarders to USER32 */