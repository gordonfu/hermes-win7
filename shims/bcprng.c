/* Windows 7 stand-in for bcryptprimitives.dll.
   Rust wheels (pydantic-core, cryptography, jiter, watchfiles, nemo_relay,
   anydoc, winpty) hard-import ProcessPrng, which is Windows 8+.
   Implemented with RtlGenRandom (advapi32 SystemFunction036), present since XP.
   ProcessPrng's contract is "always succeeds"; RtlGenRandom is the pre-Win8
   CSPRNG the API effectively wraps.
*/
#include <windows.h>

typedef BOOLEAN (WINAPI *RtlGenRandom_t)(PVOID, ULONG);

static BOOLEAN call_rtl(PVOID buf, ULONG len)
{
    static RtlGenRandom_t fn;
    static LONG state;

    if (!fn) {
        if (InterlockedCompareExchange(&state, 1, 0) != 0) {
            /* another thread is initializing; spin briefly */
            while (!fn)
                Sleep(0);
        } else {
            HMODULE adv = LoadLibraryA("advapi32.dll");
            if (adv) {
                fn = (RtlGenRandom_t)GetProcAddress(adv, "SystemFunction036");
            }
            if (!fn) {
                InterlockedExchange(&state, 0);
                return FALSE;
            }
        }
    }
    return fn(buf, len);
}

BOOL WINAPI ProcessPrng(PBYTE pbData, SIZE_T cbData)
{
    const SIZE_T CHUNK = (SIZE_T)0x10000000; /* 256 MB pieces */

    if (!pbData)
        return FALSE;
    while (cbData > 0) {
        ULONG piece = cbData > CHUNK ? (ULONG)CHUNK : (ULONG)cbData;
        if (!call_rtl(pbData, piece))
            return FALSE;
        pbData += piece;
        cbData -= piece;
    }
    return TRUE;
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved)
{
    (void)inst;
    (void)reason;
    (void)reserved;
    return TRUE;
}