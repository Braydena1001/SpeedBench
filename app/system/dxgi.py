import ctypes


_DXGI_ERROR_NOT_FOUND = 0x887A0002
_IDXGI_FACTORY1_ENUM_ADAPTERS1_SLOT = 12
_IDXGI_ADAPTER1_GET_DESC1_SLOT = 10
_IUnknown_RELEASE_SLOT = 2


class _Guid(ctypes.Structure):
    _fields_ = [
        ("data1", ctypes.c_uint32),
        ("data2", ctypes.c_uint16),
        ("data3", ctypes.c_uint16),
        ("data4", ctypes.c_ubyte * 8),
    ]


class _Luid(ctypes.Structure):
    _fields_ = [
        ("low_part", ctypes.c_uint32),
        ("high_part", ctypes.c_int32),
    ]


class _DxgiAdapterDesc1(ctypes.Structure):
    _fields_ = [
        ("description", ctypes.c_wchar * 128),
        ("vendor_id", ctypes.c_uint32),
        ("device_id", ctypes.c_uint32),
        ("sub_sys_id", ctypes.c_uint32),
        ("revision", ctypes.c_uint32),
        ("dedicated_video_memory", ctypes.c_size_t),
        ("dedicated_system_memory", ctypes.c_size_t),
        ("shared_system_memory", ctypes.c_size_t),
        ("adapter_luid", _Luid),
        ("flags", ctypes.c_uint32),
    ]


def _com_method(interface, slot, return_type, argument_types):
    vtable = ctypes.cast(
        interface,
        ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)),
    ).contents
    function_type = ctypes.WINFUNCTYPE(
        return_type,
        ctypes.c_void_p,
        *argument_types,
    )
    return function_type(vtable[slot])


def _release_com_object(interface):
    if interface:
        release = _com_method(
            interface,
            _IUnknown_RELEASE_SLOT,
            ctypes.c_ulong,
            [],
        )
        release(interface)


def _check_hresult(result, operation):
    if result < 0:
        raise OSError(
            f"{operation} failed with HRESULT "
            f"0x{result & 0xFFFFFFFF:08X}"
        )


def get_dxgi_adapters():
    if not hasattr(ctypes, "WinDLL"):
        return []

    dxgi = ctypes.WinDLL("dxgi")
    create_factory = dxgi.CreateDXGIFactory1
    create_factory.argtypes = [
        ctypes.POINTER(_Guid),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    create_factory.restype = ctypes.c_long

    factory_id = _Guid(
        0x770AAE78,
        0xF26F,
        0x4DBA,
        (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87),
    )
    factory = ctypes.c_void_p()
    _check_hresult(
        create_factory(ctypes.byref(factory_id), ctypes.byref(factory)),
        "CreateDXGIFactory1",
    )

    adapters = []
    try:
        enumerate_adapter = _com_method(
            factory,
            _IDXGI_FACTORY1_ENUM_ADAPTERS1_SLOT,
            ctypes.c_long,
            [ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)],
        )
        index = 0

        while True:
            adapter = ctypes.c_void_p()
            result = enumerate_adapter(factory, index, ctypes.byref(adapter))
            if result & 0xFFFFFFFF == _DXGI_ERROR_NOT_FOUND:
                break
            _check_hresult(result, "IDXGIFactory1.EnumAdapters1")

            try:
                get_description = _com_method(
                    adapter,
                    _IDXGI_ADAPTER1_GET_DESC1_SLOT,
                    ctypes.c_long,
                    [ctypes.POINTER(_DxgiAdapterDesc1)],
                )

                description = _DxgiAdapterDesc1()
                _check_hresult(
                    get_description(adapter, ctypes.byref(description)),
                    "IDXGIAdapter1.GetDesc1",
                )
                adapters.append({
                    "name": description.description,
                    "vendorId": description.vendor_id,
                    "deviceId": description.device_id,
                    "subSysId": description.sub_sys_id,
                    "vramBytes": description.dedicated_video_memory,
                })
            finally:
                _release_com_object(adapter)
            index += 1
    finally:
        _release_com_object(factory)

    return adapters
