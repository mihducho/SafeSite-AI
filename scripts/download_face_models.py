"""Tai mo hinh khuon mat vao weights/face/ (DE_TAI_DO_AN.md muc 4; nguon + giay phep: weights/NGUON_MO_HINH.md).

  - YuNet (tim mat) va SFace (vector 128 chieu) cua OpenCV Zoo: weights/face/
  - AuraFace v1 (nhan dang ResNet100, vector 512 chieu, Apache-2.0), CHI tep nhan dang glintr100.onnx cua repo
    Hugging Face fal/AuraFace-v1 (repo con co bo tim mat SCRFD, landmark, tuoi/gioi tinh: KHONG tai, khong dung):
    weights/face/auraface/
  - MiniFASNet V2 va V1SE (chong gia mao, Apache-2.0 theo minivision-ai/Silent-Face-Anti-Spoofing; ghep 2 mo hinh nhu
    test.py cua repo goc), tu ban sao trong so Hugging Face yakhyo/uniface-weights: weights/face/minifasnet/
  - CHI KHI CO --buffalo-l: w600k_r50.onnx (nhan dang ResNet50 @ WebFace600K) trong goi buffalo_l cua InsightFace.
    Giay phep: "non-commercial research purposes only" -> CHI dung trong script danh gia (danh_gia_lfw.py,
    kiem_tra_auraface.py); cau hinh ung dung khong cho chon. Khong cai goi insightface; chi lay DUNG 1 tep trong
    buffalo_l.zip (GitHub release v0.7): doc muc luc cuoi tep zip roi tai rieng doan du lieu cua tep do (HTTP Range),
    giai nen, kiem CRC32 theo muc luc zip. InsightFace khong cong bo SHA-256: ghi SHA-256 do luc tai lan dau.

Chay:  .venv\\Scripts\\python.exe scripts\\download_face_models.py              (bo qua tep da co va dung SHA-256)
       .venv\\Scripts\\python.exe scripts\\download_face_models.py --force      (tai lai)
       .venv\\Scripts\\python.exe scripts\\download_face_models.py --buffalo-l  (them w600k_r50, chi de danh gia)

Tep Hugging Face tai theo commit co dinh (REV) va kiem SHA-256 (lay tu API cua Hugging Face ngay 22/12/2026): sai thi
xoa tep vua tai, bao loi. Tep da co ma sai SHA-256 thi tai lai. Tai xong thu nap (OpenCV / ONNX Runtime) de chac tep
dung. Tep mo hinh khong dua vao git (.gitignore: weights/*).
"""
import argparse
import hashlib
import struct
import sys
import urllib.request
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import DEFAULT_SETTINGS, ROOT, load_settings
from src.face.face_detector import quiet_opencv_logs

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models"
HF = "https://huggingface.co"
AURAFACE_REV = "af6d057c9b0ec4071d4c49c80e3539258798b609"   # fal/AuraFace-v1, commit 26/08/2024
UNIFACE_REV = "ec6221554255eb07731c5428e599b7f21dc169ec"    # yakhyo/uniface-weights, commit 21/12/2026
BUFFALO_L_ZIP = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip"


@dataclass(frozen=True)
class MoHinh:
    dich: str                 # duong dan tuong doi tu goc du an
    url: str
    sha256: str | None        # None: OpenCV Zoo khong cong bo SHA-256 -> chi in ra
    nap: str                  # cach thu nap: yunet | sface | onnx
    tuy_chon: bool = False    # khong co cung khong sao
    trong_zip: str | None = None   # url la tep zip: chi lay tep nay trong zip
    chi_danh_gia: bool = False     # chi tai khi co --buffalo-l (giay phep phi thuong mai, chi script danh gia)


MO_HINH = [
    MoHinh("weights/face/face_detection_yunet_2023mar.onnx",
           f"{ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx", None, "yunet"),
    MoHinh("weights/face/face_detection_yunet_2026may.onnx",
           f"{ZOO}/face_detection_yunet/face_detection_yunet_2026may.onnx", None, "yunet", tuy_chon=True),
    MoHinh("weights/face/face_recognition_sface_2021dec.onnx",
           f"{ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx", None, "sface"),
    MoHinh("weights/face/auraface/glintr100.onnx", f"{HF}/fal/AuraFace-v1/resolve/{AURAFACE_REV}/glintr100.onnx",
           "a7933ea5330113b01c9b60351d8f4c33003f145d8470ac5f0e52ee2effe25c60", "onnx"),
    MoHinh("weights/face/minifasnet/minifasnet_v2.onnx",
           f"{HF}/yakhyo/uniface-weights/resolve/{UNIFACE_REV}/minifasnet_v2.onnx",
           "b32929adc2d9c34b9486f8c4c7bc97c1b69bc0ea9befefc380e4faae4e463907", "onnx"),
    MoHinh("weights/face/minifasnet/minifasnet_v1se.onnx",
           f"{HF}/yakhyo/uniface-weights/resolve/{UNIFACE_REV}/minifasnet_v1se.onnx",
           "ebab7f90c7833fbccd46d3a555410e78d969db5438e169b6524be444862b3676", "onnx"),
    # SHA-256 w600k_r50: InsightFace khong cong bo; day la SHA-256 do luc tai lan dau 23/12/2026 (CRC32 khop muc luc zip).
    MoHinh("weights/face/buffalo_l/w600k_r50.onnx", BUFFALO_L_ZIP,
           "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43", "onnx", trong_zip="w600k_r50.onnx",
           chi_danh_gia=True),
]


class TepQuaRange:
    """Tep chi doc tren mang (HTTP Range) du cho zipfile doc muc luc: moi read() la 1 yeu cau Range."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-0"}), timeout=60) as r:
            if r.status != 206:
                raise OSError("may chu khong ho tro tai tung doan (HTTP Range)")
            self.size = int(r.headers["Content-Range"].rsplit("/", 1)[1])

    def seek(self, off: int, whence: int = 0) -> int:
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def tell(self) -> int:
        return self.pos

    def doc(self, start: int, n: int) -> bytes:
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={start}-{start + n - 1}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    def read(self, n: int = -1) -> bytes:
        n = self.size - self.pos if n is None or n < 0 else min(n, self.size - self.pos)
        if n <= 0:
            return b""
        data = self.doc(self.pos, n)
        self.pos += len(data)
        return data


def tai_tep_trong_zip(url: str, ten: str, tmp: Path) -> None:
    """Chi tai tep `ten` trong zip o `url` vao tmp; kiem CRC32 va kich thuoc theo muc luc zip."""
    f = TepQuaRange(url)
    info = zipfile.ZipFile(f).getinfo(ten)  # zipfile doc muc luc cuoi tep: vai yeu cau Range nho
    hdr = f.doc(info.header_offset, zipfile.sizeFileHeader)
    n_ten, n_them = struct.unpack("<2H", hdr[26:30])
    bat_dau = info.header_offset + zipfile.sizeFileHeader + n_ten + n_them
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise OSError(f"kieu nen {info.compress_type} chua ho tro")
    giai = zlib.decompressobj(-15) if info.compress_type == zipfile.ZIP_DEFLATED else None
    crc = so_byte = 0
    req = urllib.request.Request(url, headers={"Range": f"bytes={bat_dau}-{bat_dau + info.compress_size - 1}"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as out:
        while block := r.read(1 << 20):
            data = giai.decompress(block) if giai else block
            crc, so_byte = zlib.crc32(data, crc), so_byte + len(data)
            out.write(data)
        if giai:
            data = giai.flush()
            crc, so_byte = zlib.crc32(data, crc), so_byte + len(data)
            out.write(data)
    if crc != info.CRC or so_byte != info.file_size:
        raise OSError(f"CRC32 / kich thuoc khong khop muc luc zip ({so_byte} byte)")
    print(f"   {ten}: lay {info.compress_size / 1e6:.1f} MB trong {f.size / 1e6:.1f} MB cua tep zip, CRC32 dung", flush=True)


def sha256_tep(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def try_load(path: Path, cach: str) -> str | None:
    """Thu nap; tra ve None neu duoc, nguoc lai la thong bao loi."""
    try:
        if cach == "yunet":
            cv2.FaceDetectorYN.create(str(path), "", (320, 320), 0.7, 0.3, 5000)
        elif cach == "sface":
            cv2.FaceRecognizerSF.create(str(path), "")
        else:
            import onnxruntime as ort
            s = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
            i, o = s.get_inputs()[0], s.get_outputs()[0]
            return None if i.shape and o.shape else "khong doc duoc dau vao / dau ra"
        return None
    except ImportError:
        return "chua cai onnxruntime (pip install -r requirements.txt)"
    except Exception as e:  # cv2.error, onnxruntime loi tep hong
        return str(e).strip().splitlines()[-1]


def download(m: MoHinh, dest: Path, force: bool) -> str:
    if dest.exists() and not force:
        if m.sha256 is None or sha256_tep(dest) == m.sha256:
            return "da co"
        print(f"   {dest.name}: SHA-256 khong khop, tai lai", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    try:
        if m.trong_zip:
            tai_tep_trong_zip(m.url, m.trong_zip, tmp)
        else:
            urllib.request.urlretrieve(m.url, tmp)
    except Exception as e:  # mang loi, 404, repo can dang nhap, CRC sai...
        tmp.unlink(missing_ok=True)
        return f"KHONG TAI DUOC ({e})"
    if m.sha256 is not None and (got := sha256_tep(tmp)) != m.sha256:
        tmp.unlink(missing_ok=True)
        return f"KHONG TAI DUOC (SHA-256 {got} khac {m.sha256})"
    tmp.replace(dest)
    return f"da tai {dest.stat().st_size / 1e6:.1f} MB"


def main():
    parser = argparse.ArgumentParser(description="Tai mo hinh khuon mat (YuNet, SFace, AuraFace, MiniFASNet) vao weights/face/.")
    parser.add_argument("--force", action="store_true", help="Tai lai ca tep da co.")
    parser.add_argument("--buffalo-l", action="store_true",
                        help="Them w600k_r50.onnx cua InsightFace buffalo_l (phi thuong mai, CHI de danh gia).")
    parser.add_argument("--settings", default=str(DEFAULT_SETTINGS))
    args = parser.parse_args()
    quiet_opencv_logs()

    s = load_settings(args.settings)
    face, cgm = s["face"], s["chong_gia_mao"]
    dang_dung = {Path(face["detector_model"]).resolve(), Path(face["recognizer_model"]).resolve()}
    for p in (face.get("auraface_model") if face["recognizer"] == "auraface" else None,
              cgm.get("model") if cgm["bat"] else None):
        if p:
            dang_dung.add(Path(p).resolve())

    failed = []
    for m in MO_HINH:
        if m.chi_danh_gia and not args.buffalo_l:
            continue
        dest = (ROOT / m.dich).resolve()
        status = download(m, dest, args.force)
        if dest.exists():
            err = try_load(dest, m.nap)
            status += " | nap OK" if err is None else f" | KHONG nap duoc: {err}"
            if err and not m.tuy_chon:
                failed.append(m.dich)
            status += f" | sha256 {sha256_tep(dest)[:16]}..."
        elif not m.tuy_chon:
            failed.append(m.dich)
        mark = ("(dang dung)" if dest in dang_dung else "(danh gia)" if m.chi_danh_gia else "(tuy chon)" if m.tuy_chon
                else "")
        print(f"{m.dich:50s} {mark:12s} {status}", flush=True)
    unknown = {str(p) for p in dang_dung} - {str((ROOT / m.dich).resolve()) for m in MO_HINH}
    if unknown:
        print(f"Canh bao: cau hinh tro toi tep khong co trong danh sach tai: {sorted(unknown)}")
    if failed:
        sys.exit(f"Loi: thieu hoac hong mo hinh: {failed}")
    print("Xong. Nguon va giay phep: weights/NGUON_MO_HINH.md")


if __name__ == "__main__":
    main()
