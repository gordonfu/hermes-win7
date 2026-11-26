/* Windows 7 stand-in for api-ms-win-core-synch-l1-2-0.dll.
   WaitOnAddress arrived in Windows 8. Rust wheels (pydantic-core, cryptography,
   jiter) hard-import it. This uses only Vista/Windows 7 primitives: a critical
   section and auto-reset events. Wake does not block if nobody is waiting.
*/
#include <windows.h>
#include <string.h>

struct waiter {
    volatile void *addr;
    HANDLE event;
    struct waiter *next;
    int signaled;
};

static CRITICAL_SECTION g_lock;
static struct waiter *g_waiters;
static INIT_ONCE g_once = INIT_ONCE_STATIC_INIT;

static BOOL CALLBACK init_lock(PINIT_ONCE once, PVOID param, PVOID *ctx)
{
    (void)once;
    (void)param;
    (void)ctx;
    InitializeCriticalSection(&g_lock);
    return TRUE;
}

static void ensure_lock(void)
{
    InitOnceExecuteOnce(&g_once, init_lock, NULL, NULL);
}

static int values_equal(const volatile void *addr, const void *cmp, SIZE_T size)
{
    if (size == 1)
        return *(const volatile unsigned char *)addr == *(const unsigned char *)cmp;
    if (size == 2)
        return *(const volatile unsigned short *)addr == *(const unsigned short *)cmp;
    if (size == 4)
        return *(const volatile unsigned int *)addr == *(const unsigned int *)cmp;
    if (size == 8)
        return *(const volatile unsigned long long *)addr == *(const unsigned long long *)cmp;
    return memcmp((const void *)addr, cmp, size) == 0;
}

static void unlink_waiter(struct waiter *target)
{
    struct waiter **pp = &g_waiters;
    while (*pp) {
        if (*pp == target) {
            *pp = target->next;
            return;
        }
        pp = &(*pp)->next;
    }
}

BOOL WINAPI WaitOnAddress(volatile VOID *Address, PVOID CompareAddress,
                          SIZE_T AddressSize, DWORD dwMilliseconds)
{
    struct waiter w;
    DWORD waited;

    if (!Address || !CompareAddress || (AddressSize != 1 && AddressSize != 2 &&
                                        AddressSize != 4 && AddressSize != 8)) {
        SetLastError(ERROR_INVALID_PARAMETER);
        return FALSE;
    }
    if (!values_equal(Address, CompareAddress, AddressSize))
        return TRUE;

    ensure_lock();
    w.addr = Address;
    w.event = CreateEventW(NULL, FALSE, FALSE, NULL);
    w.next = NULL;
    w.signaled = 0;
    if (!w.event)
        return FALSE;

    EnterCriticalSection(&g_lock);
    if (!values_equal(Address, CompareAddress, AddressSize)) {
        LeaveCriticalSection(&g_lock);
        CloseHandle(w.event);
        return TRUE;
    }
    w.next = g_waiters;
    g_waiters = &w;
    LeaveCriticalSection(&g_lock);

    waited = WaitForSingleObject(w.event, dwMilliseconds);

    EnterCriticalSection(&g_lock);
    unlink_waiter(&w);
    LeaveCriticalSection(&g_lock);
    CloseHandle(w.event);

    if (waited == WAIT_OBJECT_0)
        return TRUE;
    SetLastError(ERROR_TIMEOUT);
    return FALSE;
}

static void wake_matching(void *Address, int all)
{
    struct waiter *cur;
    int woke = 0;

    ensure_lock();
    EnterCriticalSection(&g_lock);
    for (cur = g_waiters; cur; cur = cur->next) {
        if (cur->addr == Address && !cur->signaled) {
            cur->signaled = 1;
            SetEvent(cur->event);
            woke++;
            if (!all)
                break;
        }
    }
    LeaveCriticalSection(&g_lock);
    (void)woke;
}

VOID WINAPI WakeByAddressSingle(PVOID Address)
{
    if (Address)
        wake_matching(Address, 0);
}

VOID WINAPI WakeByAddressAll(PVOID Address)
{
    if (Address)
        wake_matching(Address, 1);
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved)
{
    (void)inst;
    (void)reserved;
    if (reason == DLL_PROCESS_DETACH)
        return TRUE;
    return TRUE;
}
