"""Liệt kê webcam theo đúng thứ tự số mà OpenCV dùng với DirectShow (cv2.CAP_DSHOW), kèm tên Windows đặt cho camera.

Chạy:  .venv\\Scripts\\python.exe scripts\\ds_camera.py

Dùng trong script khác: tim_so_camera("rapoo") -> số của camera có tên chứa "rapoo" (không phân biệt hoa thường).
OpenCV không đọc được tên camera, nên tên lấy thẳng từ DirectShow của Windows (cùng cách OpenCV đếm camera).
Ứng dụng chạy cổng dùng Media Foundation (camera.backend: msmf), thường cùng thứ tự số nhưng Windows không bảo đảm.
Máy không phải Windows: danh sách rỗng.
"""
import ctypes
import sys
import uuid

_CLSID_SYSTEM_DEVICE_ENUM = "62BE5D10-60EB-11d0-BD3B-00A0C911CE86"
_IID_ICREATE_DEV_ENUM = "29840822-5B84-11D0-BD3B-00A0C911CE86"
_CLSID_VIDEO_INPUT_DEVICE = "860BB310-5D01-11d0-BD3B-00A0C911CE86"  # nhóm "thiết bị nhận hình" của DirectShow
_IID_IPROPERTY_BAG = "55272A00-42CB-11CE-8135-00AA004BB851"
_VT_BSTR = 8


def _guid(chuoi: str):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(chuoi).bytes_le)


def _ham(p: ctypes.c_void_p, thu_tu: int, *kieu):
    """Hàm thứ `thu_tu` trong bảng hàm của đối tượng COM p (đối số đầu tiên luôn là chính p)."""
    bang = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kieu)(bang[thu_tu])


def _tha(p: ctypes.c_void_p) -> None:
    if p:
        _ham(p, 2)(p)  # IUnknown::Release


def _doc_ten(bag: ctypes.c_void_p, oleaut32) -> str:
    bien = (ctypes.c_ubyte * 24)()  # VARIANT: 24 byte trên máy 64 bit (16 trên 32 bit), ban đầu rỗng
    hr = _ham(bag, 3, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_void_p)(  # IPropertyBag::Read
        bag, "FriendlyName", ctypes.addressof(bien), None)
    if hr != 0:
        return ""
    try:
        if int.from_bytes(bytes(bien[0:2]), "little") != _VT_BSTR:
            return ""
        p = ctypes.c_void_p.from_buffer(bien, 8).value
        return ctypes.wstring_at(p) if p else ""
    finally:
        oleaut32.VariantClear(ctypes.addressof(bien))


def ds_camera() -> list[str]:
    """Tên các camera, vị trí trong danh sách = số camera của OpenCV (CAP_DSHOW). Lỗi hoặc không phải Windows: []."""
    if sys.platform != "win32":
        return []
    ole32, oleaut32 = ctypes.WinDLL("ole32"), ctypes.WinDLL("oleaut32")
    ole32.CoInitialize.argtypes = [ctypes.c_void_p]
    ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                                       ctypes.POINTER(ctypes.c_void_p)]
    oleaut32.VariantClear.argtypes = [ctypes.c_void_p]
    khoi_tao = ole32.CoInitialize(None) in (0, 1)  # S_OK / S_FALSE: phải gọi CoUninitialize khi xong
    clsid_enum, iid_enum = _guid(_CLSID_SYSTEM_DEVICE_ENUM), _guid(_IID_ICREATE_DEV_ENUM)
    nhom, iid_bag = _guid(_CLSID_VIDEO_INPUT_DEVICE), _guid(_IID_IPROPERTY_BAG)
    dev_enum, ds_mk, ten = ctypes.c_void_p(), ctypes.c_void_p(), []
    try:
        if ole32.CoCreateInstance(ctypes.addressof(clsid_enum), None, 1, ctypes.addressof(iid_enum),
                                  ctypes.byref(dev_enum)) != 0:
            return []
        hr = _ham(dev_enum, 3, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_ulong)(  # CreateClassEnumerator
            dev_enum, ctypes.addressof(nhom), ctypes.byref(ds_mk), 0)
        if hr != 0 or not ds_mk:  # S_FALSE: không có camera nào
            return []
        tiep = _ham(ds_mk, 3, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_ulong))  # Next
        while True:
            mk, so = ctypes.c_void_p(), ctypes.c_ulong()
            if tiep(ds_mk, 1, ctypes.byref(mk), ctypes.byref(so)) != 0 or not mk:
                break
            bag = ctypes.c_void_p()
            try:
                hr = _ham(mk, 9, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                    mk, None, None, ctypes.addressof(iid_bag), ctypes.byref(bag))  # IMoniker::BindToStorage
                ten.append(_doc_ten(bag, oleaut32) if hr == 0 and bag else "")
            finally:
                _tha(bag)
                _tha(mk)
        return ten
    except OSError:
        return []
    finally:
        _tha(ds_mk)
        _tha(dev_enum)
        if khoi_tao:
            ole32.CoUninitialize()


def tim_so_camera(chuoi: str, ten: list[str] | None = None) -> int:
    """'1' -> 1; 'rapoo' -> số của camera duy nhất có tên chứa 'rapoo'. Không thấy / nhiều camera khớp: ValueError."""
    chuoi = chuoi.strip()
    if chuoi.isdigit():
        return int(chuoi)
    ten = ds_camera() if ten is None else ten
    dang_co = ", ".join(f"số {i}: {t or '(không tên)'}" for i, t in enumerate(ten)) or "không thấy camera nào"
    if not chuoi:
        raise ValueError(f"Chưa nhập số hoặc tên camera. Đang có: {dang_co}")
    khop = [i for i, t in enumerate(ten) if chuoi.lower() in t.lower()]
    if len(khop) == 1:
        return khop[0]
    if not khop:
        raise ValueError(f'Không có camera nào tên chứa "{chuoi}". Đang có: {dang_co}')
    raise ValueError(f'Có {len(khop)} camera tên chứa "{chuoi}", gõ rõ hơn hoặc dùng số. Đang có: {dang_co}')


if __name__ == "__main__":
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.mariadb_cli import in_duoc_tieng_viet
    in_duoc_tieng_viet()
    ds = ds_camera()
    if not ds:
        print("Không thấy camera nào (hoặc máy không phải Windows).")
    for i, t in enumerate(ds):
        print(f"  số {i}: {t or '(không tên)'}")
