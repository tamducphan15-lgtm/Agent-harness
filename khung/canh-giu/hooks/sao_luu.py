"""Sao lưu cả trợ lý sang folder người dùng chọn: mỗi ngày một tệp nén, tự mở ra kiểm, tự dọn bản cũ. Chạy nền lúc mở và đóng phiên.
Không có gì đi đâu khác ngoài folder đó. Người dùng chưa chọn thì không làm gì, bao-tri nhắc."""
import contextlib, csv, datetime as dt, fcntl, io, os, re, shutil, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

NOI, MOC_SL = CANH / "noi-sao-luu", LOGS / "sao-luu.json"         # NOI: một dòng, đường dẫn folder người dùng chọn
BO_QUA = {".git", "thu-vien", "__pycache__", "cach-ly", "ket-qua", "lay-lai"}
MAU_TEN = re.compile(r"tro-ly-(\d{4}-\d\d-\d\d(?:-giu-\d{4})?)\.zip")


def noi_luu():
    """Folder người dùng chọn, hoặc None. Nhận cả đường dẫn kiểu Windows."""
    s = doc_tay(NOI).strip().strip("\"'")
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
        with contextlib.suppress(OSError, zipfile.BadZipFile):          # bỗng mất nhiều tệp thì giữ thêm bản trước, đừng đè
            with zipfile.ZipFile(dich) as cu:
                if n < 0.8 * len(cu.namelist()):
                    os.replace(dich, noi / f"tro-ly-{bay_gio():%Y-%m-%d}-giu-{bay_gio():%H%M}.zip")
        os.replace(tam, dich)
    finally:
        tam.unlink(missing_ok=True)
    don(noi)
    return dich, n


def nhac_sao_luu():
    """Câu cần nói với người dùng về sao lưu, hoặc None."""
    m, nay = doc_json(MOC_SL, {}), bay_gio().timestamp()
    if noi_luu() and not m.get("chon"):         # người dùng tự viết tệp noi-sao-luu
        ghi_json(MOC_SL, {**m, "chon": nay})
    if not noi_luu():
        return None if nay - m.get("nhac", 0) < 7 * 86400 else "dữ liệu chỉ nằm trên máy này, hỏng ổ là mất. Mở Tro ly, chọn số 7 để chọn nơi sao lưu, chỉ làm một lần"
    qua = int((nay - m.get("xong", m.get("chon", nay))) // 86400)
    return f"đã {qua} ngày không sao lưu được: {m.get('loi') or 'chưa rõ lý do'}" if qua >= 3 else None


# ---------- lấy lại ----------
TAM_LAY = CANH / "lay-lai"          # giải nén hết vào đây rồi mới đổi chỗ. Có tệp "du" nghĩa là đã giải nén đủ


def gop_so(cu, nay):
    """Sổ chỉ thêm dòng (.csv, .jsonl): giữ cả dòng trong bản sao lưu lẫn dòng ghi sau đó. Việc đã gửi là đã gửi, lấy lại bản cũ không làm nó biến mất."""
    if cu.suffix == ".jsonl":
        ds = list(dict.fromkeys([*cu.read_text(errors="replace").splitlines(), *nay.read_text(errors="replace").splitlines()]))
        return "\n".join(ds) + "\n"
    doc = lambda p: [tuple(o) for o in csv.reader(open(p, newline="", errors="replace")) if o]
    t = io.StringIO()
    csv.writer(t, lineterminator="\n").writerows(sorted(dict.fromkeys([*doc(cu), *doc(nay)]), key=lambda o: o[0]))
    return t.getvalue()


def doi_cho():
    """Đưa bản vừa giải nén vào, bản hiện tại cất ở ban-cu. Bị ngắt giữa chừng thì gọi lại là làm nốt, vì thứ đã đổi chỗ không còn trong folder tạm."""
    cat = CANH / "ban-cu" / (TAM_LAY / "du").read_text().strip()

    def cat_di(p):
        d = cat / p.relative_to(GOC)
        while os.path.lexists(d):
            d = d.with_name(d.name + "-2")
        d.parent.mkdir(parents=True, exist_ok=True)
        os.rename(p, d)
    for t in (TAM_LAY / "bo").read_text().splitlines() if (TAM_LAY / "bo").is_file() else ():
        if os.path.lexists(GOC / t):
            cat_di(GOC / t)
    (TAM_LAY / "bo").unlink(missing_ok=True)
    chuyen = [q for q in (TAM_LAY / "cong-viec").iterdir()] + [q for t in ("bang-phep-cua-toi", "luat-khoa") if (q := TAM_LAY / "canh-giu" / t).exists()]
    for q in chuyen:
        p = GOC / q.relative_to(TAM_LAY)
        if os.path.lexists(p):
            cat_di(p)
        os.rename(q, p)
    for q in sorted(x for x in TAM_LAY.rglob("*") if x.is_file() and x.name != "du"):           # agent-logs, ban-cu, bo-thu: gộp vào thứ đang có
        p = GOC / q.relative_to(TAM_LAY)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_file():
            if q.suffix in (".jsonl", ".csv"):
                ghi_tep(q, gop_so(q, p))
            elif q.name == "da-chay.json":
                ghi_json(q, {**doc_json(q, {}), **doc_json(p, {})})
            d = cat / p.relative_to(GOC)
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, d)
        os.replace(q, p)
    shutil.rmtree(TAM_LAY)
    for x in ("_du-an", "_du-lieu", "_skill", "_cho-duyet", "_tha-vao-day"):
        (AGENT / x).mkdir(exist_ok=True)
    (LOGS / "cay.json").unlink(missing_ok=True)          # cây vừa đổi là do người dùng muốn, đừng báo lỡ tay
    tao_muc_luc(); noi_skill()
    git("add", "-A"); git("commit", "-qm", "Lấy lại từ bản sao lưu")


def lam_not():
    """Lần lấy lại trước bị tắt ngang: đã giải nén đủ thì làm nốt, chưa đủ thì bỏ, dữ liệu hiện tại chưa bị đụng tới. Trả về câu báo hoặc None."""
    if not TAM_LAY.is_dir():
        return None
    with khoa():
        if (TAM_LAY / "du").is_file():
            doi_cho()
            return "Lần lấy lại bản sao lưu trước bị tắt ngang, giờ đã làm nốt xong."
        shutil.rmtree(TAM_LAY)
        return "Lần lấy lại bản sao lưu trước bị tắt ngang trước khi kịp đổi gì. Dữ liệu vẫn là bản hiện tại. Muốn lấy lại thì làm lại ở số 7."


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
        if TAM_LAY.is_dir():
            return                  # đang lấy lại dở, cây lúc này thiếu trước hụt sau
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
