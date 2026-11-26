/* Windows 7 stand-ins for the WinRT error/activation API sets that
   cua-driver's COM/UIA stack imports:
     api-ms-win-core-winrt-error-l1-1-0.dll : RoOriginateErrorW
     api-ms-win-core-winrt-l1-1-0.dll        : RoGetActivationFactory

   Windows 7 does not resolve api-ms-win-core-winrt-* at all. Both are
   error-reporting / activation helpers; the no-op returns below are the
   contract-equivalent behavior for a host without WinRT. HSTRING is
   opaque here — the ABI is a pointer.
*/
#include <windows.h>

/* ---- api-ms-win-core-winrt-error-l1-1-0 ---- */

BOOL WINAPI RoOriginateErrorW(HRESULT error, UINT cchMax, LPCWSTR message)
{
    (void)cchMax;
    (void)message;
    /* FALSE = "error not logged into ETW" — allowed failure on hosts
       without WinRT telemetry. Callers ignore the return. */
    SetLastError((DWORD)error);
    return FALSE;
}

/* ---- api-ms-win-core-winrt-l1-1-0 ---- */

HRESULT WINAPI RoGetActivationFactory(void *activatableClassId, void **factory)
{
    (void)activatableClassId;
    if (factory)
        *factory = NULL;
    /* REGDB_E_CLASSNOTREGISTERED: the standard "class not registered"
       error the caller already handles when WinRT is absent. */
    return 0x80040154;
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved)
{
    (void)inst;
    (void)reason;
    (void)reserved;
    return TRUE;
}