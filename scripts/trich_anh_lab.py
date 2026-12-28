"""Cat anh tu video phong lab (DA4 D1): lay deu theo thoi gian, bo khung gan giong khung da giu, toi da N anh moi video.

  .venv\\Scripts\\python.exe scripts\\trich_anh_lab.py --buoi data\\lab_video\\buoi_A --moi-giay 0.5 --toi-da-moi-video 8

buoi_A -> data\\lab_test\\images, buoi_B -> data\\lab_tinh_chinh\\images, buoi_C -> data\\lab_test_phong_hoc\\images.
Ten anh <ten video>_<giay>.jpg (giu ten video de biet canh). Anh da co thi bo qua ca video do, khong ghi de.
Co nhat ky cua buoi (nhat_ky_<buoi>.csv canh thu muc buoi, do quay_buoi.py ghi) thi moi canh chi lay ban TOT co so lon nhat.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.config import ROOT  # noqa: E402
from src.evaluation.buoi_quay import LoiNhatKy, chon_ban_tot, doc_nhat_ky, dong_cuoi  # noqa: E402
from src.evaluation.tap_lab import BUOI_TAP, canh_cua_anh  # noqa: E402


def anh_nho(khung: np.ndarray) -> np.ndarray:
    return cv2.resize(cv2.cvtColor(khung, cv2.COLOR_BGR2GRAY), (32, 18), interpolation=cv2.INTER_AREA).astype(float)


def chon_deu(ds: list, toi_da: int) -> list:
    """toi_da phan tu cach deu, gom phan tu dau va cuoi."""
    if len(ds) <= toi_da:
        return ds
    return [ds[i] for i in np.linspace(0, len(ds) - 1, toi_da).round().astype(int)]


def trich(video: Path, moi_giay: float, toi_da: int, khac_min: float) -> list[tuple[float, bytes]]:
    """[(giay, jpeg)]. khac_min: chenh lech trung binh (0-255) cua anh 32x18 so voi khung GIU gan nhat."""
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    giu, truoc, i, tiep = [], None, 0, 0.0
    while cap.grab():
        giay = i / fps
        i += 1
        if giay + 1e-6 < tiep:
            continue
        tiep += moi_giay
        ok, khung = cap.retrieve()
        if not ok:
            continue
        nho = anh_nho(khung)
        if truoc is not None and np.abs(nho - truoc).mean() < khac_min:
            continue
        truoc = nho
        giu.append((giay, cv2.imencode(".jpg", khung, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()))
    cap.release()
    return chon_deu(giu, toi_da)


def chon_video(buoi: Path) -> list[Path]:
    """Video can cat. Khong co nhat ky (quay bang quay_video.py): lay het. Co nhat ky: bo tep hong, tep khong ro tot hay hong, va
    ban cu cua cung mot canh; in ro tung lua chon."""
    video = sorted(buoi.glob("*.mp4"))
    nhat_ky = buoi.parent / f"nhat_ky_{buoi.name}.csv"
    if not nhat_ky.is_file():
        return video
    dong = doc_nhat_ky(nhat_ky)
    cuoi, lay = dong_cuoi(dong), chon_ban_tot(dong, {v.name for v in video})
    print(f"Theo nhật ký {nhat_ky.name}: lấy {len(lay)} video, mỗi cảnh một bản tốt.")
    for v in video:
        r = cuoi.get(v.name)
        if r is None:
            print(f"  CẢNH BÁO: {v.name} có trên đĩa nhưng không có trong nhật ký, không cắt. Muốn dùng thì thêm một dòng vào nhật ký.")
        elif r["hong"] == "co":
            print(f"  {v.name}: ghi là hỏng, bỏ qua" + (f" ({r['ghi_chu']})" if r["ghi_chu"] else ""))
        elif lay[r["anh_sang"], r["canh"]] != v.name:
            print(f"  {v.name}: cảnh này đã có bản mới hơn, lấy {lay[r['anh_sang'], r['canh']]}")
    for ten in sorted(t for t, r in cuoi.items() if r["hong"] == "khong" and not (buoi / t).is_file()):
        print(f"  CẢNH BÁO: nhật ký ghi {ten} là tốt nhưng không thấy tệp")
    return sorted(buoi / t for t in lay.values())


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Cắt ảnh từ video phòng lab")
    ap.add_argument("--buoi", type=Path, required=True)
    ap.add_argument("--moi-giay", type=float, default=0.5)
    ap.add_argument("--toi-da-moi-video", type=int, default=8)
    ap.add_argument("--khac-min", type=float, default=2.0, help="Ngưỡng 'gần giống' (0-255); nhỏ hơn thì giữ nhiều khung hơn")
    ap.add_argument("--ra", type=Path, help="Thư mục tập ảnh; bỏ trống = theo tên buổi")
    a = ap.parse_args()
    if a.moi_giay <= 0 or a.toi_da_moi_video < 1:
        sys.exit("Lỗi: --moi-giay phải lớn hơn 0 và --toi-da-moi-video từ 1 trở lên")
    if a.ra is None and a.buoi.name not in BUOI_TAP:
        sys.exit(f"Lỗi: tên buổi phải là {', '.join(BUOI_TAP)} (hoặc chỉ rõ --ra)")
    if not any(a.buoi.glob("*.mp4")):
        sys.exit(f"Lỗi: không có tệp .mp4 trong {a.buoi}")
    try:
        video = chon_video(a.buoi)
    except LoiNhatKy as e:
        sys.exit(f"Lỗi: {e}")
    if not video:
        sys.exit("Lỗi: nhật ký không có bản tốt nào để cắt")
    ra = (a.ra or ROOT / "data" / BUOI_TAP[a.buoi.name]) / "images"
    ra.mkdir(parents=True, exist_ok=True)
    lay = {v.stem for v in video}
    cu = sorted({p.stem.rsplit("_", 1)[0] for p in ra.glob("*.jpg")} & ({v.stem for v in a.buoi.glob("*.mp4")} - lay))
    if cu:
        print(f"  CẢNH BÁO: {ra} đang có ảnh cắt từ bản không còn được chọn: {', '.join(cu)}. Script không tự xoá; hãy tự bỏ ra.")
    tong, theo_canh = 0, {}
    for v in video:
        if any(ra.glob(f"{v.stem}_*.jpg")):
            print(f"  {v.name}: đã có ảnh, bỏ qua")
            continue
        anh = trich(v, a.moi_giay, a.toi_da_moi_video, a.khac_min)
        for giay, jpg in anh:
            (ra / f"{v.stem}_{giay:05.1f}.jpg").write_bytes(jpg)
        canh = canh_cua_anh(f"{v.stem}_0")
        theo_canh[canh] = theo_canh.get(canh, 0) + len(anh)
        tong += len(anh)
        print(f"  {v.name}: {len(anh)} ảnh")
    print(f"Đã cắt {tong} ảnh vào {ra}. Theo cảnh: {theo_canh}")


if __name__ == "__main__":
    main()
