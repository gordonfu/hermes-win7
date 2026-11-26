/* Windows 7 stand-in for the Win8+ ole32 imports of cua-driver.
   CoIncrementMTAUsage (Win8+): create/reuse an implicit MTA apartment for the
   calling thread. On Win7 the equivalent effect for a background thread is
   CoInitializeEx(NULL, COINIT_MULTITHREADED) — it puts the thread in the MTA
   and returns S_OK/S_FALSE. The Win8 function's contract ("call from any
   thread, MTA is cleaned up on thread death") is approximated: the driver
   uses it to avoid COM init dance on worker threads; a per-thread MTA init
   is the Win7-correct behavior and is what CoInitializeEx gives us.
   Everything else forwards to the real OLE32. */
#include <windows.h>
#include <objbase.h>

HRESULT WINAPI CoIncrementMTAUsage_7(PVOID *pCookie)
{
    /* 0x400 = COINIT_DISABLE_SOLEMPTYREUSE (missing from MinGW headers) */
    HRESULT hr = CoInitializeEx(NULL, COINIT_MULTITHREADED | 0x400);
    if (pCookie)
        *pCookie = NULL;   /* no real cookie on this path */
    return hr == RPC_E_CHANGED_MODE ? S_FALSE : hr;
}

/* Remaining exports forward to OLE32. The linker does this via the .def. */