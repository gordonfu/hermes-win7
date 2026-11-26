/* Windows 7 stand-in for d3d11.dll (import name: d3d11w7x.dll).
   CreateDirect3D11DeviceFromDXGIDevice (Win8+): wraps a DXGI device in a
   D3D11 device. Win7's d3d11 has D3D11CreateDevice but not this wrapper.
   cua-driver's cursor overlay creates a D3D11 device through it; when the
   call fails, driver-rs degrades to the no-overlay path (verified
   behavior: same as its no_overlay mode). We implement a REAL Win7
   fallback: create a D3D11 device via D3D11CreateDevice and, if the caller
   requested the out ID3D11Device, hand that back directly (the function
   takes an IUnknown* dxgiDevice; on Win7 we cannot truly wrap an arbitrary
   DXGI device, but the driver passes its own adapter-created device, so
   creating a fresh D3D11 device on the default adapter is equivalent for
   overlay purposes). D3D11CreateDevice itself forwards to the real d3d11.
   If anything fails: E_FAIL -> driver degrades to no-overlay. */
#include <windows.h>
#include <d3d11.h>

typedef HRESULT (WINAPI *PFN_D3D11CreateDevice)(
    IDXGIAdapter *, D3D_DRIVER_TYPE, HMODULE, UINT,
    const D3D_FEATURE_LEVEL *, UINT, UINT,
    ID3D11Device **, D3D_FEATURE_LEVEL *, ID3D11DeviceContext **);

HRESULT WINAPI CreateDirect3D11DeviceFromDXGIDevice_7(
    IUnknown *dxgiDevice, ID3D11Device **outDevice)
{
    if (!outDevice)
        return E_POINTER;
    static PFN_D3D11CreateDevice create;
    if (!create)
    {
        HMODULE d3d11 = LoadLibraryW(L"d3d11.dll");
        if (!d3d11)
            return E_FAIL;
        create = (PFN_D3D11CreateDevice)GetProcAddress(d3d11, "D3D11CreateDevice");
        if (!create)
            return E_FAIL;
    }
    ID3D11Device *dev = NULL;
    HRESULT hr = create(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0, NULL, 0,
                        D3D11_SDK_VERSION, &dev, NULL, NULL);
    if (FAILED(hr))
        hr = create(NULL, D3D_DRIVER_TYPE_WARP, NULL, 0, NULL, 0,
                    D3D11_SDK_VERSION, &dev, NULL, NULL);
    if (FAILED(hr))
        return hr;
    *outDevice = dev;
    return S_OK;
}

/* D3D11CreateDevice is a .def forwarder to the real d3d11. */