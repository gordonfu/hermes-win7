/* Windows 7 stand-in for GetSystemTimePreciseAsFileTime (Windows 8+).
   Same FILETIME shape as GetSystemTimeAsFileTime, which Windows 7 has.
   Precision is coarser. That is the equivalent, not a clock rewrite.
*/
#include <windows.h>

VOID WINAPI GetSystemTimePreciseAsFileTime(LPFILETIME lpSystemTimeAsFileTime)
{
    GetSystemTimeAsFileTime(lpSystemTimeAsFileTime);
}
