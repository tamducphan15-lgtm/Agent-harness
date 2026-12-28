"""Phần dùng chung của bốn hook và các lệnh trong canh-giu/lenh."""
import contextlib, csv, datetime as dt, fcntl, functools, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata
import html, zipfile
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
AGENT, CANH, LOGS = GOC / "cong-viec", GOC / "canh-giu", GOC / "agent-logs"
DU_AN, CHO_DUYET, CONG_CU = AGENT / "_du-an", AGENT / "_cho-duyet", AGENT / "_cong-cu"
DU_LIEU, NHAT_KY = AGENT / "_du-lieu", LOGS / "nhat-ky"
NHA = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
NOI_SKILL = [NHA / "skills", *(NHA / "plugins" / x for x in ("cache", "marketplaces", "store", "synced"))]

TRAN_GOI, TRAN_GIAY, TRAN_LOI = 150, 60 * 60, 3
NGHI_TOI_DA = 300          # khoảng lặng dài hơn 5 phút là đang chờ người, không tính vào 60 phút
KHOA_PHIEN = 60 * 60       # phiên im quá 60 phút thì nhả dự án
TEP_HE_THONG = {"trang-thai.md", "da-lam-ngoai.csv", "de-bai.md"}
TEP_KHOA = {"da-lam-ngoai.csv", "de-bai.md", "so-du-an.csv"}
TEP_LUAT = {"luat.md", "claude.md", "claude.local.md", "agents.md", ".mcp.json"}
SO_CAI = ("da-lam-ngoai.csv", "de-bai.md")     # bản gốc ở agent-logs/, trong dự án chỉ là bản sao


def bay_gio():
    return dt.datetime.now().astimezone()


def khong_dau(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def trong(p, goc):
    return p == goc or goc in p.parents


def duong_dan(p, cwd):
    """Đường dẫn thật, đã gỡ symlink và '..'."""
    return Path(os.path.realpath(os.path.join(cwd, os.path.expanduser(p))))


def doc_vao():
    return json.load(sys.stdin)


def trong_pham_vi(d):
    """Chỉ canh các phiên mở trong cong-viec/. Phiên đã canh thì canh tới cùng, kể cả khi cwd đổi."""
    if re.fullmatch(r"[\w-]+", d.get("session_id", "")) and tep_phien(d["session_id"]).exists():
        return True
    return any(p and trong(duong_dan(p, "/"), AGENT) for p in (d.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")))


# ---------- cây việc ----------
# Folder không có dấu _ là một ngăn việc. Folder có dấu _ là hộc chứa đồ: _skill/, _du-lieu/, _du-an/ có ở mọi ngăn,
# _cong-cu/, _cho-duyet/, _tha-vao-day/ chỉ có ở gốc. cong-viec/ là ngăn gốc.
# Vị trí quyết định phạm vi: thứ đặt ở ngăn cha dùng được cho mọi ngăn con.
THA = AGENT / "_tha-vao-day"          # người dùng thả tài liệu vào đây, thủ thư xếp vào đúng ngăn
TEN_GIU = {"_du-an", "_cho-duyet", "_du-lieu", "_skill", "_cong-cu", "_tha-vao-day"}


def cac_nut():
    """Mọi ngăn, gốc đứng đầu, cha trước con."""
    kq, cho = [], [AGENT]
    while cho:
        n = cho.pop(0)
        kq.append(n)
        if len(n.relative_to(AGENT).parts) < 5:
            cho[:0] = sorted(p for p in n.iterdir() if p.is_dir() and not p.is_symlink() and p.name[0] not in "._")
    return kq


def ma_nut(n):
    return "" if n == AGENT else n.relative_to(AGENT).as_posix()


def nut(ma):
    """Ngăn theo đường dẫn, hoặc None."""
    return next((n for n in cac_nut() if ma_nut(n) == ma.strip("/")), None) if ma.strip("/") else AGENT


def duong_len(n):
    """Từ gốc xuống tới ngăn này."""
    return [p for p in [*reversed(n.parents), n] if p == AGENT or AGENT in p.parents]


def doc_tay(p):
    """Tệp người dùng có thể sửa tay: Notepad thêm BOM hoặc lưu UTF-16, bàn phím Mac gõ dấu rời. Không có thì rỗng."""
    b = p.read_bytes() if p.is_file() else b""
    return unicodedata.normalize("NFC", b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")).replace("\r\n", "\n")


def doc_luat(n):
    """(tên hiển thị, khi nào dùng, [luật])."""
    p, ten, khi, luat = n / "LUAT.md", n.name, "", []
    if p.is_file() and not p.is_symlink():
        for d in doc_tay(p).splitlines():
            d = d.strip()
            if d.startswith("# "): ten = d[2:].strip()
            elif d.lower().startswith("khi nào:"): khi = d[8:].strip()
            elif d.startswith("- "): luat.append(d[2:].strip())
    return ten, khi, luat


def skill_cua(n):
    """{tên: (đường dẫn, mô tả)} các skill đặt ngay tại ngăn này."""
    kq = {}
    for p in sorted((n / "_skill").glob("*/SKILL.md")):
        m = re.search(r"(?m)^description:\s*(.+)$", p.read_text(errors="replace")[:3000])
        kq[p.parent.name] = (p, m[1].strip()[:300] if m else "")
    return kq


def ten_day_du(n):
    return " > ".join(doc_luat(x)[0] for x in duong_len(n)[1:]) or "Việc chung"


def tim_skill(ten):
    """Đường dẫn SKILL.md theo tên, ở ngăn nào cũng được."""
    return next((sk[ten][0] for n in cac_nut() if ten in (sk := skill_cua(n))), None)


def cac_du_an(mau="*"):
    """Folder dự án ở mọi ngăn. Đường dẫn phải là thật: code tự do có thể đã thay folder bằng symlink."""
    return [p for n in cac_nut() for p in (n / "_du-an").glob(f"*/*/{mau}") if re.match(r"[A-Z]+-\d+-", p.name) and p.is_dir() and p.resolve() == p]


def nut_cua(p):
    """Ngăn chứa đường dẫn này."""
    n = AGENT
    for t in p.relative_to(AGENT).parts[:5]:
        if t[0] in "._" or (n / t).is_symlink() or not (n / t).is_dir():
            break
        n /= t
    return n


# ---------- trạng thái của harness, nằm trong agent-logs/ ----------
@contextlib.contextmanager
def khoa():
    LOGS.mkdir(exist_ok=True)
    with open(LOGS / ".khoa", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


HONG = LOGS / "hong"


def doc_json(p, mac_dinh):
    """Tệp trạng thái. Hỏng thì cất vào agent-logs/hong/ rồi dùng mặc định, để một tệp hỏng không làm cả trợ lý đứng. bao-tri báo người dùng."""
    if not p.exists():
        return mac_dinh
    kieu = lambda v: float if type(v) is int else type(v)
    try:
        x = json.loads(p.read_text())
        if mac_dinh is not None and kieu(x) != kieu(mac_dinh):
            raise ValueError
    except (ValueError, IsADirectoryError):
        HONG.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            os.replace(p, HONG / f"{bay_gio():%Y%m%d-%H%M%S}-{p.name}")
        return mac_dinh
    if isinstance(mac_dinh, dict):          # thiếu khoá hay sai kiểu thì chỉ khoá đó về mặc định
        return {**mac_dinh, **{k: v for k, v in x.items() if mac_dinh.get(k) is None or kieu(v) == kieu(mac_dinh[k])}}
    return x


def moi_hong(ten, gio=24):
    """Tệp trạng thái này có vừa bị hỏng không."""
    return any(p.name.removesuffix(".da-bao").endswith("-" + ten) and time.time() - p.stat().st_ctime < gio * 3600 for p in HONG.iterdir()) if HONG.is_dir() else False


def ghi_json(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    tam = p.with_suffix(f".{os.getpid()}.tam")
    tam.write_text(json.dumps(x, ensure_ascii=False, indent=1))
    os.replace(tam, p)


def ghi_tep(p, s):
    """Thay hẳn tệp chứ không ghi xuyên qua symlink, vì code tự do có thể đã đặt symlink trong dự án."""
    with tempfile.NamedTemporaryFile("w", dir=p.parent, prefix=".tam-", delete=False, newline="") as t:
        t.write(s)
    os.chmod(t.name, 0o644)
    os.replace(t.name, p)


def tep_phien(sid):
    return LOGS / "phien" / f"{sid}.json"


def tep_dem(ma):
    return LOGS / "du-an" / f"{ma}.json"


def doc_phien(sid):
    return doc_json(tep_phien(sid), {"du_an": None, "skill": [], "ngan": [], "viec": "", "theo": {}, "da_nap": [], "chi_doc": False, "de_bai": [], "luot": 0, "da_nhac": 0, "cho_duyet": {}})


def khoa_dem(ph, sid):
    """Đếm theo dự án, hoặc theo phiên khi chưa có dự án."""
    return ph["du_an"] or f"phien-{sid}"


def doc_dem(ma):
    return doc_json(tep_dem(ma), {"goi": 0, "giay": 0, "lan_cuoi": 0, "loi": {}, "soat_tra_lai": 0, "code": None})


def cong_dem(ma, khoa_loi=None):
    """Cộng một lần gọi, thời gian làm việc và số lần lặp cùng một lỗi. Gọi bên trong khoa()."""
    x, t = doc_dem(ma), bay_gio().timestamp()
    x["goi"] += 1
    if x["lan_cuoi"]:
        x["giay"] += min(t - x["lan_cuoi"], NGHI_TOI_DA)
    x["lan_cuoi"] = t
    if khoa_loi:
        x["loi"][khoa_loi] = x["loi"].get(khoa_loi, 0) + 1
    ghi_json(tep_dem(ma), x)


def cham_tran(x):
    if x["goi"] >= TRAN_GOI:
        return f"đã gọi {x['goi']} lần"
    if x["giay"] >= TRAN_GIAY:
        return f"đã làm {int(x['giay'] // 60)} phút"
    if any(n >= TRAN_LOI for n in x["loi"].values()):
        return f"một lỗi lặp {TRAN_LOI} lần"


def nho_tien_trinh(ph, moi=False):
    """Nhớ cửa sổ Claude Code đang chạy phiên này, lấy lúc nhận tin (moi). Lần sau thấy lại đúng số đó mới tin, phòng khi hook được gọi qua
    một tiến trình trung gian. Cửa sổ chết rồi thì hook cuối cùng thấy số khác, số cũ vẫn giữ."""
    if moi:
        ph["cua_so"] = [os.getppid(), ph.get("cua_so", [0])[0] == os.getppid()]
    elif ph.get("cua_so", [0])[0] == os.getppid():
        ph["cua_so"] = [os.getppid(), True]


def da_tat(k):
    """Cửa sổ của phiên này đã tắt hẳn, kể cả bị tắt ngang."""
    ma, chac = (k.get("cua_so") or [0, False])[:2]
    if not chac:
        return False
    try:
        os.kill(ma, 0)
    except ProcessLookupError:
        return True
    except OSError:
        pass
    return False


def phien_khac_giu(sid, tu=None):
    """Mã các dự án mà phiên khác đang mở để ghi. tu: kể cả phiên đã xong nhưng còn làm sau thời điểm này."""
    t, kq = bay_gio().timestamp(), set()
    for p in (LOGS / "phien").glob("*.json"):
        k = doc_json(p, {})
        if p.stem != sid and tu and k.get("lan_cuoi", 0) >= tu and not k.get("chi_doc"):
            kq.add(k.get("du_an"))
        elif p.stem != sid and not k.get("chi_doc") and not k.get("ket_thuc") and t - k.get("lan_cuoi", 0) < KHOA_PHIEN and not da_tat(k):
            kq.add(k.get("du_an"))
    return kq


def gan_phien(sid, ma):
    """Gắn phiên với dự án. Phiên khác đang giữ thì phiên này chỉ được đọc. Gọi bên trong khoa()."""
    t, ban = bay_gio().timestamp(), ma in phien_khac_giu(sid)
    ph = doc_phien(sid)
    ph.update(du_an=ma, chi_doc=ban, ket_thuc=False, lan_cuoi=t)
    ghi_json(tep_phien(sid), ph)
    return ph


def mo_lai(sid, ma):
    """Mở lại dự án cũ cho phiên, kèm việc và các lệnh cấm của việc đó. Gọi bên trong khoa()."""
    ph, n = gan_phien(sid, ma), nut_cua(folder_du_an(ma))
    ph["viec"] = ma_nut(n)
    ph["ngan"] = list(dict.fromkeys([*ph["ngan"], *(ma_nut(m) for m in duong_len(n)[1:])]))
    ghi_json(tep_phien(sid), ph)
    if not ph["chi_doc"] and ph["de_bai"]:
        ghi_so(ma, folder_du_an(ma), "de-bai.md", "## {}\n{}\n\n".format(*ph["de_bai"][-1]))
    return ph


def quen_mo(sid, ds, cong_cu):
    """Trợ lý sửa tệp có sẵn của đúng một dự án cũ mà quên mở dự án đó: trả về mã dự án, để code mở giúp. Không thì None."""
    ph = doc_phien(sid)
    da = {p for p in cac_du_an() if any(trong(q, p) for q in ds)}
    if ph["du_an"] or len(da) != 1 or not all(q.is_file() and trong(q, *da) for q in ds):
        return None
    ma = re.match(r"[A-Z]+-\d+", min(da).name)[0]
    cam = (tra_bang(cong_cu, ph["skill"] + ph["ngan"] + [ma_nut(n) for n in duong_len(nut_cua(min(da)))[1:]]) or ("",))[0] == "CAM"
    return None if cam or ma in phien_khac_giu(sid) else ma


# ---------- dự án ----------
def folder_du_an(ma):
    if ma and re.fullmatch(r"[A-Z]+-\d+", ma):
        return next(iter(cac_du_an(f"{ma}-*")), None)


def dung_skill(sid, ten):
    """Nhớ skill đang dùng trong phiên: dòng riêng của nó trong bảng phép có hiệu lực tới hết phiên. Gọi bên trong khoa()."""
    ph = doc_phien(sid)
    if ten not in ph["skill"] and tim_skill(ten):
        ph["skill"] = [*ph["skill"], ten]
        ghi_json(tep_phien(sid), ph)


def ten_folder(ten, dai=40):
    """Quy ước tên folder: viết thường, không dấu, nối bằng gạch ngang. "Chăm sóc khách" -> cham-soc-khach. Mọi folder do hệ thống đặt đều qua đây."""
    t = re.sub(r"[^a-z0-9]+", "-", khong_dau(ten).lower()).strip("-")
    if len(t) > dai:
        t = t[:dai + 1].rpartition("-")[0] or t[:dai]
    return f"viec-{t}" if re.fullmatch(r"con|prn|aux|nul|(com|lpt)\d", t) else t       # tên Windows không cho dùng


def tao_du_an(ten, muc_tieu="", n=None):
    """Tạo dự án mới trong ngăn n, trả về mã."""
    ten = ten_folder(ten) or "viec"
    so = max([int(p.name.split("-")[1]) for p in cac_du_an()], default=0) + 1
    ma = f"DA-{so:04d}"
    f = (n or AGENT) / "_du-an" / f"{bay_gio():%Y/%m}" / f"{ma}-{ten}"
    (f / "ben-ngoai").mkdir(parents=True)
    ghi_tep(f / "trang-thai.md", f"ma: {ma}\ntrang-thai: dang-lam\n---\nMục tiêu: {muc_tieu}\nRàng buộc:\nĐã xong:\nQuyết định và lý do:\nCòn lại:\n")
    return ma


def mo_tu_dong(sid):
    """Mở dự án cho phiên, đặt tên theo lời người dùng. Gọi bên trong khoa()."""
    ph = doc_phien(sid)
    loi = che(" ".join(ph["de_bai"][-1][1].split())) if ph["de_bai"] else "viec moi"
    ten = re.sub(r"(?:~|/|[A-Za-z]:[\\/])[^,;\"']*?\.\w{2,5}\b", " ", loi)         # bỏ đường dẫn, kể cả tên tệp có dấu cách
    n = nut(ph["viec"]) if ph["viec"] else AGENT
    ma = tao_du_an(" ".join(re.sub(r"\S*[/\\]\S*", " ", ten).split()[:8]), loi[:300], n)
    ph = gan_phien(sid, ma)
    ph["viec"] = ma_nut(n or AGENT)
    ph["ngan"] = list(dict.fromkeys([*ph["ngan"], *(ma_nut(m) for m in duong_len(n or AGENT)[1:])]))
    ghi_json(tep_phien(sid), ph)
    f = folder_du_an(ma)
    ghi_so(ma, f, "de-bai.md", "".join(f"## {g}\n{l}\n\n" for g, l in ph["de_bai"]))
    return f


def doi_viec(ph, n, ra, khai=False):
    """Phiên chuyển sang ngăn n: dự án của việc cũ để đó, quay lại thì mở lại. khai: trợ lý vừa nói rõ dự án đang mở thuộc ngăn n,
    nên dời luôn dự án đó. Gọi bên trong khoa()."""
    ph["ngan"] = list(dict.fromkeys([*ph["ngan"], *(ma_nut(m) for m in duong_len(n)[1:])]))
    if ma_nut(n) == ph["viec"]:
        return
    cu, f = ph["du_an"], folder_du_an(ph["du_an"])
    if not khai:
        ph["theo"][ph["viec"]] = cu
    ph["viec"] = ma_nut(n)
    ph["du_an"] = None if khai else ph["theo"].get(ph["viec"])
    if ph["du_an"] or not f:
        return
    if nut_cua(f) == n:
        ph["du_an"] = cu
    elif khai or (f / "trang-thai.md").is_file() and (f / "trang-thai.md").stat().st_mtime >= ph["luot"] - 0.02:
        # Dự án mở ngay lúc nhận tin, trước khi biết là việc gì: đưa về đúng ngăn
        dich = n / "_du-an" / f.parent.parent.name / f.parent.name / f.name
        dich.parent.mkdir(parents=True, exist_ok=True)
        f.rename(dich)
        ph["du_an"] = cu
        ph["theo"] = {k: v for k, v in ph["theo"].items() if v != cu}
        ra.append(f"Dự án vừa mở được chuyển sang {dich.relative_to(AGENT)}/. Tệp đã làm nằm ở đó, bản chép của tệp người dùng đưa nằm ở {dich.relative_to(AGENT)}/ben-ngoai/. "
                  "Bản gốc trên máy họ vẫn ở chỗ cũ, không ai đụng tới.")


def du_an_cho(sid, p):
    """Dự án để chứa tệp mới p. Trợ lý đặt tệp trong folder của việc nào là khai việc đó, code kiểm việc đó có thật.
    Trả về (folder dự án, [lời nhắc cho trợ lý]). Gọi bên trong khoa()."""
    ph, ra, n = doc_phien(sid), [], nut_cua(p)
    viec = nut(ph["viec"]) or AGENT
    if n != AGENT and n != viec and n not in viec.parents:      # đặt ở ngăn cha của việc đang làm thì vẫn là việc đó
        doi_viec(ph, n, ra)
        ghi_json(tep_phien(sid), ph)
    f = folder_du_an(ph["du_an"]) or mo_tu_dong(sid)
    return f, ra + nhac_khai(sid)


def nhac_khai(sid):
    """Dự án đang ở chỗ dùng chung mà chưa ai nói nó thuộc việc nào: nhắc trợ lý khai, mỗi dự án một lần. Gọi bên trong khoa()."""
    ph, nha = doc_phien(sid), cac_nut()[1:]
    if ph["viec"] or not nha or not ph["du_an"] or ph.get("da_nhac_khai") == ph["du_an"]:
        return []
    ph["da_nhac_khai"] = ph["du_an"]
    ghi_json(tep_phien(sid), ph)
    return ["Chưa rõ đây là việc nào nên tệp đang ở chỗ dùng chung. Thuộc một việc thì chạy ngay `_cong-cu/mo-du-an viec <folder của việc>`, không thuộc việc nào thì thôi. "
            "Các việc: " + ", ".join(f"{ma_nut(n)} ({ten_day_du(n)})" for n in nha[:40]) + "."]


def ghi_so(ma, f, ten, chu):
    """Thêm vào sổ gốc trong agent-logs/ rồi chép sang dự án. Gọi bên trong khoa()."""
    goc = LOGS / "du-an" / f"{ma}.{ten}"
    goc.parent.mkdir(parents=True, exist_ok=True)
    if not goc.exists() and (f / ten).is_file():
        goc.write_text((f / ten).read_text())
    with open(goc, "a", newline="") as t:
        t.write(chu)
    ghi_tep(f / ten, goc.read_text())


def dau_tep(p):
    """Các dòng 'khoá: giá trị' ở đầu tệp, tới dòng ---."""
    kq = {}
    if not p.is_file():
        return kq
    for d in p.read_text(errors="replace").splitlines():
        if d.strip() == "---":
            if kq:
                break
            continue
        m = re.match(r"([\w-]+):\s*(.*)", d)
        if not m:
            break
        kq[m[1]] = m[2].strip()
    return kq


def ma_bam(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ---------- bảng phép ----------
def bang_phep():
    """[(mã, cấp, {skill}, hạn mức/ngày hoặc None)], dòng của người dùng đứng trước. Dòng sai thì báo lỗi, và chan sẽ chặn."""
    kq = []
    for rieng in (True, False):
        for d in (doc_tay(CANH / "bang-phep-cua-toi") if rieng else (CANH / "bang-phep").read_text()).splitlines():
            d = d.split("#")[0].strip()
            if not d:
                continue
            try:
                kq.append(_dong_phep(d))
            except ValueError:
                if not rieng:
                    raise
                if ma := re.match(r"[\w:*./-]+(?=\s*\|)", d):         # người dùng viết sai: cấm riêng công cụ ở dòng đó, bao-tri chỉ ra dòng sai
                    kq.append((ma[0], "CAM", {"tất cả"}, None))
    return kq


def _dong_phep(d):
    ma, cap, loai, han = (c.strip() for c in d.split("|"))
    cap = khong_dau(cap).upper()
    if cap not in ("R0", "R1", "R2", "R3", "CAM"):
        raise ValueError(f"bang-phep: cấp sai ở dòng {d}")
    return ma, cap, {"tất cả" if x.strip().lower() == "tất cả" else x.strip() for x in loai.split(",")}, None if han == "-" else han if han == "soat" else int(han)


def phep_hong():
    """Các dòng viết sai trong bảng phép riêng của người dùng."""
    kq = []
    for d in doc_tay(CANH / "bang-phep-cua-toi").splitlines():
        try:
            if d.split("#")[0].strip():
                _dong_phep(d.split("#")[0].strip())
        except ValueError:
            kq.append(d.strip()[:120])
    return kq


AN_TOAN = re.compile(r"[\w\-./,:=@%+ ]", re.U)


def tach_lenh(lenh, cwd):
    """Trả về (tên script, tham số) nếu lệnh chỉ là một script trong _cong-cu/, ngược lại None."""
    ts, dang, co, nhay = [], "", False, None
    for c in lenh.strip():
        if c in "\n\r\0":
            return None
        if nhay == "'":
            if c == "'": nhay = None
            else: dang += c
        elif nhay == '"':
            if c == '"': nhay = None
            elif c in "$`\\!": return None
            else: dang += c
        elif c in "'\"":
            nhay, co = c, True
        elif c == " ":
            if dang or co: ts.append(dang)
            dang, co = "", False
        elif AN_TOAN.match(c):
            dang += c
        else:
            return None
    if nhay:
        return None
    if dang or co:
        ts.append(dang)
    if not ts or "/" not in ts[0]:
        return None
    goc = Path(os.path.normpath(os.path.join(cwd, ts[0])))
    if goc.is_symlink() or duong_dan(ts[0], cwd).parent != CONG_CU or not goc.is_file():
        return None
    return goc.name, ts[1:]


def ma_cong_cu(tool, inp, cwd):
    """Mã để tra bảng phép."""
    if tool == "Bash":
        t = tach_lenh(inp.get("command", ""), cwd)
        return f"script:{t[0]}" if t else "chay-code"
    if tool == "Skill":
        return f"skill:{inp.get('skill', '')}"
    if tool == "WebFetch":
        m = re.match(r"https?://([^/:?#@\\]+)(?::\d+)?(?:[/?#]|$)", inp.get("url", ""))
        return f"web:{m[1].lower() if m else '?'}"
    if tool in ("Agent", "Task"):
        return f"agent:{inp.get('subagent_type', '')}"
    return tool


LUON_R3 = r"send|forward|reply|respond|delete|trash|purge|remove|share|permission|access|publish|post|pay|transfer|refund|invite"
DOC_MCP = r"(get|list|search|read|find|fetch|query|view|download)(_|$)"


NHAP_THU = re.compile(r"(?:create|update|save|add|apply)_(?!sensitive)(?:\w+_)?(?:draft|label)s?|(?:un)?label_\w+")


# Tên công cụ mở đầu bằng "get" mà bên trong có việc này thì vẫn là việc ra ngoài: search_and_delete, get_or_create_event
VIEC_NANG = {"send", "forward", "reply", "delete", "trash", "purge", "remove", "replace", "publish", "pay", "transfer", "refund", "execute"}


def xep_cap(ma):
    """Cấp cho công cụ chưa có trong bảng. HOI: để Claude Code hỏi người dùng như bình thường. None: chặn."""
    if ma.startswith("web:") and ma != "web:?":
        return "HOI"
    if ma.startswith("mcp__"):
        ten = re.sub(r"([a-z])([A-Z])", r"\1_\2", ma.split("__")[-1]).lower().replace("-", "_")
        dau, _, con = ten.partition("_")            # notion-search, slack_read_channel: bỏ tên ứng dụng ở đầu
        if con and dau in re.split(r"[^a-z0-9]+", ma[5:].rsplit("__", 1)[0].lower()) and not re.search(LUON_R3, dau) and not re.match(DOC_MCP, dau + "_"):
            ten = con
        tu = ten.split("_")
        if set(tu[1:]) & (VIEC_NANG | {"and", "or", "then"}) and not re.fullmatch(r"(un)?label_\w+", ten):
            return "R3"
        if NHAP_THU.fullmatch(ten):         # thư nháp, nhãn: chưa ra khỏi hộp thư, sửa lại được
            return "HOI"
        return "HOI" if re.match(DOC_MCP, ten) and not re.search(LUON_R3, ten.split("_", 1)[0]) else "R3"


def tra_bang(ma, skill):
    """(cấp, hạn mức) theo các skill và ngăn việc đang dùng. Có một dòng CAM khớp là cấm."""
    khop = [(cap, han) for m, cap, ds, han in bang_phep()
            if (m == ma or (m.endswith(":*") and ma.startswith(m[:-1]))) and ds & {"tất cả", *skill}]
    return next((k for k in khop if k[0] == "CAM"), khop[0] if khop else None)


def het_han(chu):
    """Ngày hết hiệu lực ghi trong đoạn chữ, dạng yyyy-mm-dd, hoặc rỗng."""
    ra = []
    for m in re.finditer(r"(?i)(?:hiệu lực|áp dụng|hết hạn|có giá trị|hạn)[^.\d]{0,40}?(?:đến|tới|hết|ngày|:)[^\d.]{0,15}(\d{1,2})[/-](\d{1,2})[/-](20\d\d)", chu):
        if re.search(r"(?i)\btừ\b(?!.*\b(?:đến|tới|hết)\b)", m[0]):         # "áp dụng từ ngày" là lúc bắt đầu
            continue
        with contextlib.suppress(ValueError):
            ra.append(dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat())
    return max(ra, default="")


def kem_han(x):
    """Luật ghi hạn đã qua thì nói rõ cho trợ lý, đừng để nó lẳng lặng áp dụng."""
    return x + (" (HẾT HẠN theo ngày ghi trong luật: đừng áp dụng, hỏi người dùng)" if (h := het_han(x)) and h < f"{bay_gio():%Y-%m-%d}" else "")


# ---------- luật khoá ----------
def phang(chu):
    """Chữ thường, một dòng, bỏ dấu trình bày và thẻ HTML, để so chữ không bị đánh lừa bởi cách viết."""
    chu = re.sub(r"(?i)<(?:br|/?(?:p|div|td|tr|li|h\d))\b[^>]*>", " ", chu)
    chu = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]*>|[*_`]", "", chu)))
    return " ".join(re.sub(r"(?<=\w)[-\u2010-\u2015](?=\w)", " ", bo_an(chu)).lower().split())


def bo_an(chu):
    """Bỏ ký tự không nhìn thấy (độ rộng 0, đảo chiều chữ, gạch nối mềm)."""
    return "".join(c for c in chu if unicodedata.category(c) != "Cf")


AN = "[ký tự ẩn]"


def lo_an(chu):
    """Hiện ký tự không nhìn thấy ra cho người duyệt thấy. Ký tự nối của emoji thì để yên."""
    return "".join(AN if unicodedata.category(c) == "Cf" and not (c == "\u200d" and i and not chu[i - 1].isalnum()) else c for i, c in enumerate(chu))


def cot_khoa(d):
    """Các cột của một dòng khoá. "Cấm", "Tối đa" viết hoa, có dấu, hay thừa gạch đứng ở hai đầu vẫn hiểu."""
    o = [x.strip().strip('"') for x in d.strip().strip("|").split("|")]
    return [khong_dau(o[0]).lower().replace(" ", "-"), *o[1:]]


def soat_luat(chu, dong=None):
    """Các luật khoá theo chữ mà đoạn này phạm. dong: thử với các dòng này thay cho luat-khoa. Khoá theo số ở soi_so."""
    tep, chu, kq = CANH / "luat-khoa", phang(chu), []
    co = lambda cum: any(re.search(rf"(?<!\w){re.escape(phang(c))}(?!\w)", chu) for c in cum.split(" / ") if c.strip())
    for d in dong if dong is not None else doc_tay(tep).splitlines():
        o = cot_khoa(d)
        if d.lstrip().startswith("#") or len(o) != 4 or o[0] not in ("cam", "phai-co") or not o[1] or (o[2] != "-" and not co(o[2])):
            continue
        if co(o[1]) == (o[0] == "cam"):
            kq.append(f"{'có chữ bị cấm' if o[0] == 'cam' else 'thiếu'} \"{o[1]}\": {o[3]}")
    return kq


SO_DV = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)*)\s*(%|phần trăm|tỷ|triệu|tr|nghìn|k|đồng|đ|ngày|tháng)(?![^\W\d_])(\d?)")


def _so_dv(m):
    """(giá trị, loại đơn vị) của một con số có đơn vị."""
    s, dv = m[1], m[2]
    v = float(re.sub(r"[.,]", "", s) if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s) else re.sub(r"[.,](?=.*[.,])", "", s).replace(",", ".")) + (int(m[3]) / 10 if m[3] else 0)
    he = {"tỷ": 1e9, "triệu": 1e6, "tr": 1e6, "nghìn": 1e3, "k": 1e3, "đồng": 1, "đ": 1}
    return (v * he[dv], "đ") if dv in he else (v * 30, "ngày") if dv == "tháng" else (v, "%" if dv == "phần trăm" else dv)


def han_so(o):
    """Dòng khoá theo số: toi-da | giảm giá / chiết khấu | 8% | lời nhắc. Trả về (cụm, giới hạn, đơn vị), sai mẫu thì None."""
    m = SO_DV.fullmatch(o[2].lower()) if len(o) == 4 and o[0] in ("toi-da", "toi-thieu") else None
    return ([c.strip().lower() for c in o[1].split(" / ") if c.strip()], *_so_dv(m)) if m else None


def khoa_so():
    """Các dòng khoá theo số: [(tên giới hạn, tối đa?, mức, đơn vị)], để soi_so dùng."""
    ds = [cot_khoa(d) for d in doc_tay(CANH / "luat-khoa").splitlines()]
    return [(f"{' / '.join(h[0])} ({o[3]})", o[0] == "toi-da", h[1], h[2]) for o in ds if (h := han_so(o))]


def dong_bo(chu):
    """Các dòng 'bo | nguyên văn luật cũ' trong bản nháp luật."""
    return [m[1].strip().removeprefix("- ") for d in chu.splitlines() if (m := re.match(r"\s*bo\s*\|\s*(\S.*)", d))]


def khoa_hong(dong):
    """Các dòng khoá sai mẫu, tức là không có tác dụng."""
    kq = []
    for d in dong:
        o = cot_khoa(d)
        if d.strip() and not d.lstrip().startswith("#") and not dong_bo(d) and not han_so(o) and not (len(o) == 4 and o[0] in ("cam", "phai-co") and o[1] and o[2]):
            kq.append(d.strip()[:120])
    return kq


# ---------- nhật ký ----------
def luhn(s):
    so = [int(c) for c in re.sub(r"\D", "", s)][::-1]
    return sum(so[0::2]) + sum(sum(divmod(2 * n, 10)) for n in so[1::2])


def che(s):
    s = re.sub(r"-----BEGIN [^-]*PRIVATE KEY-----.*?(-----END [^-]*-----|$)", "[CHE]", s, flags=re.S)
    s = re.sub(r"(?i)(mat[-_ ]?khau|mật khẩu|password|passwd|secret|token|api[-_]?key|authorization)"
               r"([\"'\\]*\s*[:=]\s*[\"'\\]*)(bearer\s+)?[^\s\"',;\\]+", r"\1\2[CHE]", s)
    s = re.sub(r"\b(sk-|ghp_|gho_|github_pat_|xox[abp]-|AKIA|AIza)[\w-]{10,}", "[CHE]", s)
    s = re.sub(r"(?i)\bbearer\s+[\w.~+/-]{16,}=*", "Bearer [CHE]", s)
    return re.sub(r"\b\d(?:[ -]?\d){12,18}\b", lambda m: "[CHE]" if luhn(m[0]) % 10 == 0 else m[0], s)


def git(*a, **k):
    # Không chạy gì theo cấu hình của repo con mà code tự do có thể tạo trong dự án
    chay = lambda: subprocess.run(["git", "-C", str(GOC), "-c", "core.fsmonitor=false", "-c", "submodule.recurse=false", "-c", "diff.ignoreSubmodules=all",
                                   "-c", "core.quotepath=off", *a], capture_output=True, text=True, errors="surrogateescape", env={**os.environ, "LC_ALL": "C"}, **k)
    r = chay()
    if r.returncode and (m := re.search(r"'(/[^']*/\.git/[^']*\.lock)'", r.stderr)) and trong(Path(m[1]), GOC / ".git"):
        # Lần trước bị tắt ngang nên khoá còn sót. Chờ đủ 10 giây để chắc không phải một lệnh git đang chạy
        with contextlib.suppress(OSError):
            time.sleep(max(0, min(10, 10 - (time.time() - os.stat(m[1]).st_mtime))))
            if time.time() - os.stat(m[1]).st_mtime >= 9.9:
                os.unlink(m[1])
        r = chay()
    return r


def tep_nhat_ky():
    return NHAT_KY / f"{bay_gio():%Y-%m-%d}.jsonl"


def ghi_nhat_ky(d, quyet, cap=None, ket_qua=None, ly_do=None, duyet=None):
    ph = doc_phien(d["session_id"])
    ma, x = ph["du_an"], doc_dem(khoa_dem(ph, d["session_id"]))
    dong = {"gio": bay_gio().isoformat(timespec="seconds"), "phien": d["session_id"], "du_an": ma,
            "model": d.get("model"), "harness": git("rev-parse", "--short", "HEAD").stdout.strip(),
            "agent": d.get("agent_type", "chinh"), "su_kien": d.get("hook_event_name"),
            "cong_cu": d.get("tool_name"), "tham_so": d.get("tool_input"), "ket_qua": ket_qua,
            "quyet": quyet, "cap": cap, "ly_do": ly_do, "ai_duyet": duyet,
            "so_lan": x["goi"], "giay": int(x["giay"])}
    for k in ("tham_so", "ket_qua"):
        if dong[k] is not None:
            s = dong[k] if isinstance(dong[k], str) else json.dumps(dong[k], ensure_ascii=False)
            s = che(s)
            dong[k] = s if len(s) <= 2000 else s[:2000] + f"… [đã cắt, gốc {len(s)} ký tự]"
    NHAT_KY.mkdir(parents=True, exist_ok=True)
    with open(tep_nhat_ky(), "a") as f:
        f.write(json.dumps(dong, ensure_ascii=False) + "\n")


def nhat_ky_ghi_duoc():
    try:
        NHAT_KY.mkdir(parents=True, exist_ok=True)
        with open(tep_nhat_ky(), "a"):
            pass
        thu = LOGS / f".thu-ghi-{os.getpid()}"          # mở được chưa chắc ghi được: ổ có thể đã đầy
        try:
            thu.write_bytes(b"0" * 65536)
        finally:
            thu.unlink(missing_ok=True)
        return True
    except OSError:
        return False


# ---------- mục lục và sổ ----------
DOC_DUOC = (".md", ".txt", ".csv", ".docx", ".pptx", ".xlsx", ".pdf")


def doc_dong(p):
    """Chữ trong tệp văn bản, Word, PowerPoint, Excel, PDF. Mỗi đoạn hoặc mỗi hàng của bảng là một dòng. Tệp hỏng thì ném lỗi."""
    duoi = p.suffix.lower()
    if duoi in (".md", ".txt", ".csv"):
        return p.read_text(errors="replace")
    bo_the = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))
    if duoi in (".docx", ".pptx", ".xlsx"):
        with zipfile.ZipFile(p) as z:
            ds = [i for i in z.infolist() if re.fullmatch(r"word/document\d*\.xml|ppt/slides/slide\d+\.xml|xl/worksheets/sheet\d+\.xml|xl/sharedStrings\.xml", i.filename)]
            if sum(i.file_size for i in ds) > 50_000_000:
                return ""
            x = {i.filename: z.read(i).decode("utf-8", "replace") for i in ds}
        if duoi != ".xlsx":
            return bo_the(re.sub(r"</w:tr>|</a:tr>", "\n", re.sub(r"</w:tc>|</a:tc>", " | ", re.sub(r"</(w|a):p>(?!</\1:tc>)", "\n", "\n".join(x.values())))))
        chung_ = [bo_the(t) for t in re.findall(r"<si\b[^>]*>(.*?)</si>", x.pop("xl/sharedStrings.xml", ""), re.S)]
        ra = []
        for t in x.values():
            for hang in re.findall(r"<row\b[^>]*>(.*?)</row>", t, re.S):
                o = []
                for the, trong_o in re.findall(r"<c\b([^>]*?)(?:/>|>(.*?)</c>)", hang, re.S):
                    v = re.search(r"<v[^>]*>(.*?)</v>", trong_o, re.S)
                    o.append(chung_[int(v[1])] if v and 't="s"' in the and v[1].isdigit() and int(v[1]) < len(chung_) else "" if v and 't="s"' in the else bo_the(v[1]) if v else bo_the(re.sub(r"<f\b.*?</f>", "", trong_o, flags=re.S)))
                if any(o):
                    ra.append(" | ".join(o))
        return "\n".join(ra) or bo_the(re.sub(r"</t>", "\n", "\n".join(x.values())))
    if duoi == ".pdf" and (py := GOC / "thu-vien" / "bin" / "python").exists():
        return subprocess.run([str(py), "-I", "-c", "import sys,pypdf; print('\\n'.join(t.extract_text() for t in pypdf.PdfReader(sys.argv[1]).pages[:200]))", str(p)],
                              capture_output=True, text=True, timeout=20).stdout
    return ""


def cat_dai(chu):
    """Cắt chuỗi quá dài không có dấu cách (ảnh mã hoá, tệp hỏng): không phải chữ cho người đọc, mà dò số trong đó thì rất lâu."""
    return re.sub(r"(\S{300})\S+", r"\1", chu)


def chu_luu(p):
    """Như doc_dong nhưng nhớ lại kết quả, và tệp hỏng thì trả về rỗng. Chỉ hook dùng được, vì ghi vào agent-logs/."""
    if p.suffix.lower() in (".md", ".txt", ".csv"):
        return cat_dai(p.read_text(errors="replace"))
    st, nho = p.stat(), LOGS / "chu" / (hashlib.md5(str(p).encode()).hexdigest() + ".json")
    x = doc_json(nho, {})
    if x.get("moc") != [st.st_size, st.st_mtime_ns]:
        try:
            chu = cat_dai(doc_dong(p)[:5_000_000])[:1_000_000]
        except Exception:           # tệp hỏng thì hỏng đủ kiểu, không kiểu nào được làm trợ lý đứng
            chu = ""
        x = {"moc": [st.st_size, st.st_mtime_ns], "chu": chu}
        ghi_json(nho, x)
    return x["chu"]


def tao_muc_luc():
    if any(p.resolve() != p or not p.is_dir() for p in (DU_AN, DU_LIEU)):
        return
    ra = ["# Mục lục dữ liệu (script tạo, đừng sửa tay)", "", "| Tệp | Nội dung | Hạn rà |", "|---|---|---|"]
    for p in tep_du_lieu():
        h, dau = {}, ""
        if p.suffix.lower() in (".md", ".txt", ".csv"):
            h = dau_tep(p) if p.stat().st_size < 100_000 else {}
            with open(p, errors="replace") as t:
                dau = h.get("mo-ta") or next((d.strip("# \n") for d in t if d.strip()), "")
        elif p.suffix.lower() in DOC_DUOC and p.stat().st_size < 20_000_000:
            dau = " / ".join([d.strip() for d in chu_luu(p).splitlines() if d.strip()][:2]) or "(không đọc được chữ trong tệp này: hỏng, hoặc chỉ có ảnh)"
        ra.append(f"| {p.relative_to(AGENT)} | {dau[:120].replace('|', '/')} | {h.get('han-ra', '')} |")
    ghi_tep(DU_LIEU / "muc-luc.md", "\n".join(ra) + "\n")
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["ma", "trang-thai", "han", "viec", "folder"])
    ten = {n: ten_day_du(n) for n in cac_nut()}
    for p in sorted(cac_du_an(), key=lambda p: p.name):
        h = dau_tep(p / "trang-thai.md")
        w.writerow([h.get("ma", p.name), h.get("trang-thai", ""), h.get("han", ""), ten.get(p.parents[3], ""), p.relative_to(AGENT)])
    ghi_tep(DU_AN / "so-du-an.csv", f.getvalue())


def ten_doc_duoc(p):
    """Tên tệp giải nén từ máy cũ có khi không phải UTF-8, in ra là lỗi."""
    return not re.search("[\\ud800-\\udfff]", str(p))


def tep_tha():
    """Tài liệu đang chờ xếp."""
    return [p for p in sorted(THA.rglob("*")) if p.is_file() and not p.is_symlink() and p.name[0] != "." and not p.name.startswith("~$") and p.name not in ("Thumbs.db", "desktop.ini") and ten_doc_duoc(p)]


def tep_du_lieu():
    """Dữ liệu của mọi ngăn. Tính cả tệp người dùng lỡ để ngay trong ngăn, để chưa kịp sắp lại thì trợ lý vẫn thấy."""
    return [p for n in cac_nut() for p in [*sorted((n / "_du-lieu").rglob("*")), *sorted(n.iterdir()), *(tep_tha() if n == AGENT else [])]
            if p.is_file() and not p.is_symlink() and p.name[0] != "." and p.name not in ("muc-luc.md", "LUAT.md", "CLAUDE.md") and ten_doc_duoc(p)]


def noi_skill():
    """Nối mọi skill trong cây vào .claude/skills để gõ được /ten-skill, và để Claude tự mở khi tiếp tân không chạy."""
    goc = AGENT / ".claude" / "skills"
    if goc.is_symlink():
        goc.unlink()
    goc.mkdir(parents=True, exist_ok=True)
    can = {k: os.path.relpath(p.parent, goc) for n in reversed(cac_nut()) for k, (p, _) in skill_cua(n).items()}
    for p in goc.iterdir():
        if p.is_symlink() and can.get(p.name) != os.readlink(p):
            p.unlink()
    for k, d in can.items():
        if not (goc / k).is_symlink() and not (goc / k).exists():
            (goc / k).symlink_to(d)


def in_du_an(ma):
    f = folder_du_an(ma)
    return f"## Trạng thái: {f.relative_to(AGENT)}/trang-thai.md\n" + (f / "trang-thai.md").read_text().strip()


# ---------- chạy code tự do trong sandbox ----------
def file_quyen(goc):
    """Nội dung cong-viec/.claude/settings.local.json cho bản đặt ở goc."""
    s = (Path(goc) / "canh-giu" / "file-quyen.json").read_text()
    if Path(goc) == GOC:            # khoá ghi LUAT.md, _skill/, _du-lieu/ của từng ngăn con
        s = s.replace('"{NGAN}"', ", ".join(json.dumps(str(n / x)) for n in cac_nut()[1:] for x in ("LUAT.md", "_skill", "_du-lieu") if (n / x).exists()) or '"{GOC}/.git"')
    s = s.replace('"{NGAN}"', '"{GOC}/.git"').replace("{GOC}", str(goc))
    return s.replace('"{SKILL}"', ", ".join(json.dumps(str(p)) for p in NOI_SKILL))


def sandbox_con_nguyen():
    """Sandbox còn đúng như khung và chặn hết mạng. Có mạng thì code tự do sẽ gửi được dữ liệu ra ngoài."""
    that = AGENT / ".claude" / "settings.local.json"
    if not that.is_file():
        return False
    x, mau = json.loads(that.read_text()), json.loads(file_quyen(GOC))
    # Chỉ được khác ở danh sách công cụ người dùng đã chọn "đừng hỏi lại"
    # Ngăn vừa thêm thì chưa có trong danh sách khoá ghi, don_sau_code lo phần đó. Danh sách được làm mới ở lần mở phiên sau
    khoa_ghi = lambda y: y.get("sandbox", {}).get("filesystem", {}).pop("denyWrite", [])
    goc = json.loads((CANH / "file-quyen.json").read_text().replace('"{NGAN}"', '"{GOC}/.git"').replace('"{SKILL}"', '""').replace("{GOC}", str(GOC)))
    khoa_ghi(mau)
    if not set(khoa_ghi(goc)) <= set(khoa_ghi(x)):
        return False
    if any(x.get(k) != v for k, v in mau.items() if k != "permissions") or x.get("disableAllHooks") \
            or not set(mau["permissions"]["deny"]) <= set(x.get("permissions", {}).get("deny", [])):
        return False
    s = x["sandbox"]
    return s["enabled"] and s["failIfUnavailable"] and not s["network"]["allowedDomains"] and "*" in s["network"]["deniedDomains"]


NOI_CODE = ("cong-viec", ":(exclude)cong-viec/.claude", ":(exclude,glob)cong-viec/**/__pycache__/**")


def cho_code_khac(khoa_d, giay=20):
    """Hai cửa sổ cùng chạy code thì không biết tệp mới là của bên nào, nên bên sau chờ bên trước xong. Trả về lý do nếu chờ mãi không được."""
    het = time.time() + giay
    while True:
        ban = [p for p in (LOGS / "du-an").glob("*.json") if p.stem != khoa_d and time.time() - p.stat().st_mtime < 60 and (c := doc_dem(p.stem)["code"]) and not c["xong"] and time.time() - c["luc"] < 60]
        if not ban:
            return None
        if time.time() > het:
            return "cửa sổ khác đang chạy code, chưa xong. Đợi một chút rồi gọi lại đúng lệnh này"
        time.sleep(0.3)


def luu_truoc_code(khoa_d, f):
    """Lưu điểm khôi phục của cả cây. Trả về lý do nếu không lưu được. Gọi bên trong khoa()."""
    if not (GOC / ".git").exists():
        return "chưa có git nên không có điểm khôi phục, người dùng cần chạy lại bộ cài"
    if (r := git("add", "-A", "-f", "--", *NOI_CODE)).returncode or \
            (git("diff", "--cached", "--quiet", "--", *NOI_CODE).returncode and (r := git("commit", "-qm", f"Trước khi chạy code ({khoa_d[:14]})", "--", *NOI_CODE)).returncode):
        return "không lưu được điểm khôi phục: " + (r.stderr or r.stdout).strip()[:200]
    x = doc_dem(khoa_d)
    x["code"] = {"luc": bay_gio().timestamp(), "folder": str(f.relative_to(GOC)) if f else None, "xong": False}
    ghi_json(tep_dem(khoa_d), x)


def don_sau_code(sid, khoa_d):
    """Code chỉ được để lại dấu vết trong dự án đang mở và _cho-duyet/. Mọi thay đổi khác trong cây được khôi phục hoặc dọn vào dự án.
    Không xoá dữ liệu: thứ bị gỡ nằm ở agent-logs/cach-ly/. Trả về các việc đã làm. Gọi bên trong khoa()."""
    x, ma = doc_dem(khoa_d), khoa_d
    if not x["code"]:
        return []
    bao, rel = [], x["code"]["folder"]
    f, kho = GOC / rel if rel else None, LOGS / "cach-ly" / f"{bay_gio():%Y%m%d-%H%M%S}-{os.getpid()}"

    def cat(p, chep=False):
        dich = kho / p.relative_to(AGENT)
        while os.path.lexists(dich):
            dich = dich.with_name(dich.name + "-2")
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dich, follow_symlinks=False) if chep else os.rename(p, dich)

    # 1. Symlink trỏ ra ngoài, tệp luật giả, repo con. Làm trước để git không đi lạc
    co = set(git("ls-files", "-z", "--", "cong-viec").stdout.split("\0"))
    for cha, ds, ts in os.walk(AGENT):
        if Path(cha) == AGENT:
            ds[:] = [d for d in ds if d != ".claude"]
        for ten in ds + ts:
            p = Path(cha) / ten
            if p.is_symlink() and (not trong(p.resolve(), AGENT) or p.is_dir() or str(p.relative_to(GOC)) not in co):
                p.unlink()
                bao.append(f"gỡ symlink {p.relative_to(AGENT)}")
            elif ten == ".claude" and p.is_dir() and not any(q.is_file() for q in p.rglob("*")):
                shutil.rmtree(p, ignore_errors=True)        # folder rỗng do sandbox để lại
            elif ten == "LUAT.md" and trong(p, CHO_DUYET):
                pass                                        # đề xuất luật, chờ duyệt
            elif ten.lower() in TEP_LUAT | {".claude", ".git"} and str(p.relative_to(GOC)) not in co:
                cat(p)
                bao.append(f"gỡ {p.relative_to(AGENT)}, tên này chỉ người dùng được đặt")
        ds[:] = [d for d in ds if os.path.isdir(os.path.join(cha, d))]
    # 2. Thứ đã có mà bị sửa, xoá, đổi tên. Bỏ qua dự án này, _cho-duyet/ và dự án mà phiên khác đang làm
    giu, sua = phien_khac_giu(sid, x["code"]["luc"]), []
    if f and (f.is_symlink() or not f.is_dir()):
        sua.append(rel)
    for d in git("status", "--porcelain", "-z", "-uno", "--no-renames", "--", *NOI_CODE).stdout.split("\0"):
        p, m = GOC / d[3:], re.search(r"(?:^|/)_du-an/\d+/\d+/([A-Z]+-\d+)-", d[3:])
        if d and not (f and trong(p, f)) and not trong(p, CHO_DUYET) and p not in (DU_AN / "so-du-an.csv", DU_LIEU / "muc-luc.md") and not (m and m[1] in giu):
            sua.append(d[3:])
    if sua and not f and (cu := quen_mo(sid, [GOC / d for d in sua], "chay-code")):
        f = folder_du_an(cu)
        sua = [d for d in sua if (GOC / d).name in SO_CAI]
        bao_mo = [f"Đã mở lại {cu} vì bạn vừa sửa tệp của dự án này, thay đổi được giữ"]
    else:
        bao_mo = []
    hong_ = []
    for d in sua:
        p = GOC / d
        for q in [*reversed([q for q in p.parents if trong(q, AGENT)]), p]:        # folder cha bị thay bằng tệp hoặc symlink
            if os.path.lexists(q) and (q.is_symlink() or (q != p and not q.is_dir())):
                cat(q)
        if p.is_file():
            cat(p, chep=True)
        if git("checkout", "HEAD", "--", d).returncode:
            hong_.append(d)
    sua = [d for d in sua if d not in hong_]
    if hong_:
        bao.append("KHÔNG khôi phục được " + ", ".join(hong_[:6]) + ", nội dung hiện tại có thể sai. Nói rõ điều này với người dùng, đừng dùng các tệp đó")
    if sua:
        bao.append("khôi phục " + ", ".join(str((GOC / d).relative_to(AGENT)) for d in sua[:6]) + (f" và {len(sua) - 6} tệp khác" if len(sua) > 6 else "") + (", sổ này chỉ hook được ghi" if bao_mo else ", ngoài dự án đang mở. Người dùng nhờ sửa dự án đó thì chạy `_cong-cu/mo-du-an mo <mã>` rồi sửa lại"))
    la = bool(bao)
    if bao_mo:
        mo_lai(sid, cu)
        bao += bao_mo
    # 3. Thứ mới tạo ngoài dự án: đưa vào dự án, chưa có thì mở. Vừa có chuyện lạ, hoặc nằm chỗ của luật, skill, dữ liệu, thì cất đi
    moi = [GOC / d[3:].rstrip("/") for d in git("status", "--porcelain", "-z", "-unormal", "--no-renames", "--", *NOI_CODE).stdout.split("\0") if d.startswith("??")]
    if not f and not la:            # code tự tạo folder dự án đúng kiểu thì nhận luôn
        cu = {m[1] for x in co if (m := re.match(r"(.*/_du-an/\d+/\d+/[^/]+)/", x))}
        for p in cac_du_an():
            if str(p.relative_to(GOC)) not in cu and re.match(r"[A-Z]+-\d+", p.name)[0] not in giu:
                gan_phien(sid, re.match(r"[A-Z]+-\d+", p.name)[0])
                f = p
                break
    cua_ban = [p for ma_ in giu if (p := folder_du_an(ma_))]
    while lon := [p for p in moi if any(trong(q, p) and q != p for q in cua_ban)]:         # git gộp cả folder mới thành một dòng: mở ra tới dự án của phiên khác
        moi = [p for p in moi if p not in lon] + [q for p in lon for q in p.iterdir()]
    for p in moi:
        m = re.search(r"(?:^|/)_du-an/\d+/\d+/([A-Z]+-\d+)-", str(p.relative_to(GOC)) + "/")
        if (f and (trong(p, f) or trong(f, p))) or trong(p, CHO_DUYET) or trong(p, THA) or p in (DU_AN / "so-du-an.csv", DU_LIEU / "muc-luc.md") or (m and m[1] in giu) \
                or not os.path.lexists(p):
            continue
        khac = set(p.relative_to(AGENT).parts[:-1]) & {"_skill", "_du-lieu", "_cong-cu"} or p.name in TEN_GIU
        if la or khac or p.is_symlink() or p.name.startswith(".") or p.name == "__pycache__" or (p.is_dir() and any((p / t).exists() for t in ("LUAT.md", *TEN_GIU))):
            cat(p)
            bao.append(f"cất {p.relative_to(AGENT)}")
            continue
        if not f:                   # dự án đang mở thì tệp do code làm rơi ra vẫn thuộc dự án đó, không phải lời khai việc mới
            f, nhac = du_an_cho(sid, p)
            bao += nhac
        dich = f / p.name
        if dich.is_file():
            cat(dich, chep=True)
        elif dich.exists():
            cat(p)
            continue
        os.rename(p, dich)
        bao.append(f"đã chuyển {p.name} vào {f.relative_to(AGENT)}/")
    for p in (DU_AN, DU_LIEU, CHO_DUYET, THA):
        p.mkdir(exist_ok=True)
    # 4. Sổ luôn lấy từ bản gốc
    for ten in SO_CAI if f and not khoa_d.startswith("phien-") else ():
        goc = LOGS / "du-an" / f"{ma}.{ten}"
        if goc.exists() and ((f / ten).is_symlink() or not (f / ten).is_file() or (f / ten).read_text(errors="replace") != goc.read_text()):
            if os.path.lexists(f / ten):
                cat(f / ten)
            ghi_tep(f / ten, goc.read_text())
            bao.append(f"khôi phục {ten}, chỉ hook được ghi")
    x["code"]["xong"] = True
    ghi_json(tep_dem(khoa_d), x)
    return bao


# ---------- khai báo hook ----------
def cau_hinh_hook(goc):
    # Đường dẫn đầy đủ, vì app desktop có thể không có PATH của terminal
    python = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
    def h(ten, matcher=None, **them):
        x = {"hooks": [{"type": "command", "command": python,
                        "args": ["-B", f"{goc}/canh-giu/hooks/{ten}.py"], "timeout": 30, **them}]}
        return [{"matcher": matcher, **x} if matcher else x]
    return {"PreToolUse": h("chan", "*", onFailure="block"),
            "PostToolUse": h("ghi-vet", "*"), "PostToolUseFailure": h("ghi-vet", "*"),
            "UserPromptSubmit": h("ghi-vet") + h("tiep-tan"),
            "Stop": h("kiem-xong", timeout=60), "MessageDisplay": h("giu-chu", timeout=60), "SessionStart": h("bao-tri", timeout=60), "SessionEnd": h("bao-tri")}


def gan_hook(goc=GOC):
    """Gắn lớp canh vào cài đặt Claude Code, giữ nguyên mọi hook khác. Trả về True nếu vừa phải sửa."""
    NHA.mkdir(exist_ok=True)
    tep = NHA / "settings.json"
    cu = json.loads(tep.read_text()) if tep.exists() and tep.read_text().strip() else {}
    truoc = json.dumps(cu, sort_keys=True)
    cu.pop("disableAllHooks", None)
    hooks = cu.setdefault("hooks", {})
    cua_minh = lambda h: any("/canh-giu/hooks/" in str(x) for y in h.get("hooks", []) for x in y.get("args", []))
    for sk in list(hooks):
        hooks[sk] = [h for h in hooks[sk] if not cua_minh(h)]
    for sk, h in cau_hinh_hook(goc).items():
        hooks.setdefault(sk, []).extend(h)
    cu["hooks"] = {k: v for k, v in hooks.items() if v}
    if json.dumps(cu, sort_keys=True) == truoc:
        return False
    if tep.exists():
        shutil.copy2(tep, NHA / f"settings.json.truoc-tro-ly-{bay_gio():%Y%m%d%H%M%S}")
    tep.write_text(json.dumps(cu, ensure_ascii=False, indent=2) + "\n")
    return True


def theo_tu_khoa(loi):
    """Các ngăn có tên hoặc cụm từ ở dòng Khi nào nằm nguyên trong lời nhắn, cụm dài trước. Dùng khi AI chọn ngăn bị hỏng hay chọn sót."""
    dau = khong_dau(loi).lower() == loi.lower()         # người dùng gõ không dấu
    gon = lambda s: " " + " ".join(re.findall(r"\w+", (khong_dau(s) if dau else unicodedata.normalize("NFC", s)).lower())) + " "
    cau, kq = gon(loi), []
    for n in cac_nut()[1:]:
        ten, khi, _ = doc_luat(n)
        cum = [c for c in (gon(c) for c in [ten, *re.split(r"[,;.:/()]| hoặc | và ", khi)]) if len(c.split()) >= 2 and c in cau]
        if cum:
            kq.append((max(map(len, cum)), len(n.parts), n))
    kq = [n for *_, n in sorted(kq, key=lambda x: (-x[0], -x[1]))]
    return [n for n in kq if not any(n in m.parents for m in kq)]            # đã có ngăn con thì thôi ngăn cha


def tep_nghi():
    """Tệp dữ liệu đang chờ người dùng xác nhận là trùng hay lỗi thời."""
    kq = set()
    for t in ("chuyen", "chuyen-thu-thu"):
        for d in (CHO_DUYET / t).read_text(errors="replace").splitlines() if (CHO_DUYET / t).is_file() else ():
            o = [x.strip() for x in d.split("|")]
            if o[0] in ("trung", "cu"):
                kq.update(x for x in o[1:] if (AGENT / x).is_file())
    return kq


TRANG_THAI = {"OK": "thành công", "LOI": "CHƯA ĐI, máy chủ báo lỗi", "KHONG DUYET": "CHƯA ĐI, người dùng không đồng ý", "KHONG RO": "KHÔNG RÕ đã đi hay chưa"}


def ghi_ngoai(ph, cc, trang_thai, inp, ket=""):
    """Một dòng trong sổ việc ra bên ngoài. Gọi bên trong khoa()."""
    t, f = io.StringIO(), folder_du_an(ph["du_an"])
    csv.writer(t, lineterminator="\n").writerow([bay_gio().isoformat(timespec="seconds"), cc, trang_thai, che(json.dumps(inp, ensure_ascii=False)), che(ket)[:500],
                                                  che(" ".join(ph["de_bai"][-1][1].split()))[:200] if ph["de_bai"] else ""])
    with open(LOGS / "da-lam-ngoai.csv", "a", newline="") as s:
        s.write(t.getvalue())
    if f:
        ghi_so(ph["du_an"], f, "da-lam-ngoai.csv", t.getvalue())


def ghi_khong_duyet(sid):
    """Thẻ đã đưa ra mà lệnh không chạy, tức là người dùng không đồng ý. Không có hook nào báo việc này, nên xét lúc hết lượt
    hoặc lúc họ nhắn câu mới. Gọi bên trong khoa()."""
    ph = doc_phien(sid)
    if cho := ph.pop("cho_duyet", None):
        for cc, inp in cho.values():
            ghi_ngoai(ph, cc, "KHONG DUYET", inp)
        ghi_json(tep_phien(sid), ph)


def da_lam_ngoai(tu="", toi_da=12):
    """Các việc đã làm ra bên ngoài (gửi thư, tạo lịch...), mới nhất trước, theo sổ do code ghi. tu: lọc theo từ khoá."""
    p, ra = LOGS / "da-lam-ngoai.csv", []
    if not p.is_file():
        return ra
    can = khong_dau(tu).lower().split()
    with open(p, newline="", errors="replace") as f:
        for o in reversed(list(csv.reader(f))[-3000:]):
            if len(o) < 4 or not all(t in khong_dau(" ".join(o)).lower() for t in can):
                continue
            try:
                x = json.loads(o[3])
            except ValueError:
                x = {}
            chu = "; ".join(f"{k}: {' '.join(str(v).split())[:160]}" for k, v in x.items() if v) if isinstance(x, dict) else o[3][:300]
            ra.append(f"{o[0][:16].replace('T', ' ')} | {o[1].split('__')[-1]} | {TRANG_THAI.get(o[2], TRANG_THAI['KHONG RO'])} | {chu[:420]}" + (f" | lúc đó người dùng nhờ: \"{o[5]}\"" if len(o) > 5 and o[5] else ""))
            if len(ra) >= toi_da:
                break
    return ra
