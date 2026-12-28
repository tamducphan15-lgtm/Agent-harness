"""Sao lưu cả trợ lý sang folder người dùng chọn: mỗi ngày một tệp nén, tự mở ra kiểm, tự dọn bản cũ. Chạy nền lúc mở và đóng phiên.
Không có gì đi đâu khác ngoài folder đó. Người dùng chưa chọn thì không làm gì, bao-tri nhắc."""
import datetime as dt, fcntl, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

NOI, MOC_SL = CANH / "noi-sao-luu", LOGS / "sao-luu.json"         # NOI: một dòng, đường dẫn folder người dùng chọn
BO_QUA = {".git", "thu-vien", "__pycache__", "cach-ly", "ket-qua"}
MAU_TEN = re.compile(r"tro-ly-(\d{4}-\d\d-\d\d)\.zip")


def noi_luu():
    """Folder người dùng chọn, hoặc None. Nhận cả đường dẫn kiểu Windows."""
    s = NOI.read_text(errors="replace").strip().strip("\"'") if NOI.is_file() else ""
    if m := re.match(r"([A-Za-z]):[\\/]?(.*)", s):
        s = f"/mnt/{m[1].lower()}/" + m[2].replace("\\", "/")
    return Path(os.path.expanduser(s)) if s else None


def loi_noi(p):
    """Vì sao không dùng folder này được, hoặc None."""
    if not p.is_absolute() or trong(p.resolve(), GOC) or trong(GOC, p.resolve()):
        return "phải là một folder nằm ngoài folder trợ lý"
    if not p.is_dir():
        return "không thấy folder này. Ổ ngoài thì đã cắm chưa?"
    try:
        (p / ".thu-ghi").write_text("a"); (p / ".thu-ghi").unlink()
    except OSError:
        return "không ghi được vào folder này"


def cac_ban(noi):
    """[(ngày, tệp)], mới nhất trước."""
    return sorted(((m[1], p) for p in noi.iterdir() if (m := MAU_TEN.fullmatch(p.name))), reverse=True)


def cac_tep_luu():
    for cha, ds, ts in os.walk(GOC):
        ds[:] = [d for d in ds if d not in BO_QUA and not (Path(cha) / d).is_symlink()]
        for t in ts:
            p = Path(cha) / t
            if p.is_file() and not p.is_symlink() and t not in (".khoa", ".thu-thu", ".sao-luu"):
                yield p


def don(noi):
    """Giữ 14 ngày gần nhất, mỗi tháng một bản trong 12 tháng. Chỉ đụng tới tệp đúng tên do code đặt."""
    ban, giu, thang = cac_ban(noi), set(), set()
    for i, (n, p) in enumerate(ban):
        if i < 14 or (n[:7] not in thang and len(thang) < 12):
            giu.add(p)
        thang.add(n[:7])
    for _, p in ban:
        if p not in giu:
            p.unlink()


def sao_luu():
    """Trả về (tệp, số tệp bên trong). Không được thì ném OSError kèm lý do."""
    noi = noi_luu()
    if not noi:
        raise OSError("chưa chọn nơi sao lưu")
    if ly := loi_noi(noi):
        raise OSError(ly)
    dich = noi / f"tro-ly-{bay_gio():%Y-%m-%d}.zip"
    tam, n = dich.with_suffix(".dang-ghi"), 0
    try:
        with zipfile.ZipFile(tam, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
            for p in cac_tep_luu():
                try:
                    z.write(p, p.relative_to(GOC).as_posix())
                    n += 1
                except FileNotFoundError:           # tệp vừa bị xoá trong lúc nén
                    pass
        with zipfile.ZipFile(tam) as z:             # mở lại kiểm từng tệp, bản hỏng thì không thay bản cũ
            if z.testzip() or not {"cong-viec/CLAUDE.md", "canh-giu/bang-phep"} <= set(z.namelist()):
                raise OSError("bản nén bị hỏng")
        os.replace(tam, dich)
    finally:
        tam.unlink(missing_ok=True)
    don(noi)
    return dich, n


def nhac_sao_luu():
    """Câu cần nói với người dùng về sao lưu, hoặc None."""
    m, nay = doc_json(MOC_SL, {}), bay_gio().timestamp()
    if not noi_luu():
        return None if nay - m.get("nhac", 0) < 7 * 86400 else "dữ liệu chỉ nằm trên máy này, hỏng ổ là mất. Mở Tro ly, chọn số 7 để chọn nơi sao lưu, chỉ làm một lần"
    qua = int((nay - m.get("xong", m.get("chon", nay))) // 86400)
    return f"đã {qua} ngày không sao lưu được: {m.get('loi') or 'chưa rõ lý do'}" if qua >= 3 else None


def goi_nen():
    if noi_luu() and not os.environ.get("HARNESS_THU"):
        subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main():
    LOGS.mkdir(exist_ok=True)
    with open(LOGS / ".sao-luu", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return                  # đang có một lượt khác
        m = doc_json(MOC_SL, {})
        dau = ma_bam(sorted([p.relative_to(GOC).as_posix(), p.stat().st_size, p.stat().st_mtime_ns] for p in cac_tep_luu() if not trong(p, LOGS)))
        if m.get("dau") == dau and m.get("ngay") == f"{bay_gio():%Y-%m-%d}":
            return                  # hôm nay đã có bản của đúng nội dung này
        try:
            tep, n = sao_luu()
            ghi_json(MOC_SL, {**m, "dau": dau, "ngay": f"{bay_gio():%Y-%m-%d}", "xong": bay_gio().timestamp(), "tep": str(tep), "so": n, "loi": None})
        except (OSError, zipfile.BadZipFile) as e:
            ghi_json(MOC_SL, {**m, "loi": str(e)[:200]})


if __name__ == "__main__":
    main()
