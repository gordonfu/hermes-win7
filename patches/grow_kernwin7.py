"""Grow kernwin7.c with real Win7 implementations of ProcThreadAttribute*,
and update kernwin7.def. Idempotent."""
from pathlib import Path

p = Path(r"D:\HermesPortable\Win7\shims\kernwin7.c")
src = p.read_text(encoding="utf-8")
MARKER = "InitializeProcThreadAttributeList"
if MARKER not in src:
    addition = r'''
/* ---- Windows 7 implementations of the three ProcThreadAttribute APIs ----
   cua-driver hard-imports these for CreateProcess attribute lists. Windows 7
   has none of them, so the attribute-list contract is implemented over a
   caller-allocated fixed-size block: Initialize sizes/fills a small header,
   Update stores {Attribute, lpValue, cbSize} entries, Delete is a no-op
   (nothing here is owned by the list). Callers that require a
   PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE cannot work on Win7 anyway (no
   ConPTY); cua-driver degrades to spawning without the attribute, the same
   way Hermes' pipe fallback does. */

typedef struct {
    DWORD_PTR Attribute;
    PVOID lpValue;
    SIZE_T cbSize;
} WIN7_ATTR_ENTRY;

typedef struct {
    DWORD dwCount;      /* number of stored attributes */
    DWORD dwAllocated;  /* number of slots */
} WIN7_ATTR_HDR;

#define WIN7_ATTR_HDR_SIZE 16  /* two DWORDs, natural alignment */

WINAPI BOOL InitializeProcThreadAttributeList(
    OUT LPVOID lpAttributeList,
    IN DWORD dwAttributeCount,
    IN DWORD dwFlags,
    IN OUT PSIZE_T lpSize)
{
    WIN7_ATTR_HDR *hdr;
    WIN7_ATTR_ENTRY *entries;

    (void)dwFlags;
    if (!lpSize)
        return FALSE;
    if (!lpAttributeList) {
        *lpSize = WIN7_ATTR_HDR_SIZE + (SIZE_T)dwAttributeCount * sizeof(WIN7_ATTR_ENTRY);
        SetLastError(ERROR_INSUFFICIENT_BUFFER);
        return FALSE;
    }
    hdr = (WIN7_ATTR_HDR *)lpAttributeList;
    entries = (WIN7_ATTR_ENTRY *)((BYTE *)lpAttributeList + WIN7_ATTR_HDR_SIZE);
    hdr->dwCount = 0;
    hdr->dwAllocated = dwAttributeCount;
    ZeroMemory(entries, (SIZE_T)dwAttributeCount * sizeof(WIN7_ATTR_ENTRY));
    *lpSize = WIN7_ATTR_HDR_SIZE + (SIZE_T)dwAttributeCount * sizeof(WIN7_ATTR_ENTRY);
    return TRUE;
}

WINAPI BOOL UpdateProcThreadAttribute(
    IN OUT LPVOID lpAttributeList,
    IN DWORD dwFlags,
    IN DWORD_PTR Attribute,
    IN PVOID lpValue,
    IN SIZE_T cbSize,
    OUT PVOID lpPreviousValue,
    OUT PSIZE_T lpReturnSize)
{
    WIN7_ATTR_HDR *hdr;
    WIN7_ATTR_ENTRY *entries, *slot;
    DWORD i;

    (void)dwFlags;
    (void)lpPreviousValue;
    (void)lpReturnSize;
    if (!lpAttributeList)
        return FALSE;
    hdr = (WIN7_ATTR_HDR *)lpAttributeList;
    entries = (WIN7_ATTR_ENTRY *)((BYTE *)lpAttributeList + WIN7_ATTR_HDR_SIZE);
    for (i = 0; i < hdr->dwCount; i++) {
        if (entries[i].Attribute == Attribute) {
            entries[i].lpValue = lpValue;
            entries[i].cbSize = cbSize;
            return TRUE;
        }
    }
    if (hdr->dwCount >= hdr->dwAllocated) {
        SetLastError(ERROR_INSUFFICIENT_BUFFER);
        return FALSE;
    }
    slot = &entries[hdr->dwCount++];
    slot->Attribute = Attribute;
    slot->lpValue = lpValue;
    slot->cbSize = cbSize;
    return TRUE;
}

WINAPI VOID DeleteProcThreadAttributeList(IN LPVOID lpAttributeList)
{
    (void)lpAttributeList;  /* nothing owned; caller frees the block */
}
'''
    p.write_text(src + addition, encoding="utf-8")
    print("kernwin7.c grown")
else:
    print("kernwin7.c already has the additions")

d = Path(r"D:\HermesPortable\Win7\shims\kernwin7.def")
lines = d.read_text(encoding="ascii").splitlines()
if "EXPORTS" not in lines:
    raise SystemExit("bad def file")
idx = lines.index("EXPORTS") + 1
for name in ["InitializeProcThreadAttributeList", "UpdateProcThreadAttribute", "DeleteProcThreadAttributeList"]:
    if not any(l.strip() == name for l in lines):
        lines.insert(idx, f"    {name}")
        idx += 1
d.write_text("\n".join(lines) + "\n", encoding="ascii")
print("def updated; export count:", sum(1 for l in lines if l.startswith("    ")))