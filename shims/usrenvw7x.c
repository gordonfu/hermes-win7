/* Windows 7 stand-in for userenv.dll (import name: usrenvw7x.dll).
   cua-driver imports CreateAppContainerProfile / DeleteAppContainerProfile
   (Win8+) to run browser processes in an AppContainer sandbox. Win7 has no
   AppContainer infrastructure; the only safe equivalent is "no sandbox" -
   return an error so the driver launches the process unsandboxed (same as
   running without the sandbox flag). Everything else forwards to USERENV. */
#include <windows.h>

HRESULT WINAPI CreateAppContainerProfile_7(
    PCWSTR pszMoniker, PCWSTR pszDisplayName, PCWSTR pszDescription,
    const VOID *pCapabilities, DWORD dwCapabilityCount, VOID **ppSid, void **ppszObjectPath)
{
    (void)pszMoniker; (void)pszDisplayName; (void)pszDescription;
    (void)pCapabilities; (void)dwCapabilityCount; (void)ppSid; (void)ppszObjectPath;
    return E_NOTIMPL;  /* Win7: no AppContainer; caller falls back to unsandboxed */
}

HRESULT WINAPI DeleteAppContainerProfile_7(PCWSTR pszMoniker)
{
    (void)pszMoniker;
    return E_NOTIMPL;
}