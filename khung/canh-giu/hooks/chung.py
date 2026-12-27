"""Phần dùng chung của bốn hook và các lệnh trong canh-giu/lenh."""
import contextlib, csv, datetime as dt, fcntl, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, unicodedata
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
AGENT, CANH, LOGS = GOC / "Agent", GOC / "canh-giu", GOC / "agent-logs"
HO_SO, CHO_DUYET, CONG_CU = AGENT / "ho-so", AGENT / "cho-duyet", AGENT / "cong-cu"
THE, NHAT_KY = AGENT / "tri-thuc" / "the", LOGS / "nhat-ky"
NHA = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
NOI_SKILL = [NHA / "skills", *(NHA / "plugins" / x for x in ("cache", "marketplaces", "store", "synced"))]

TRAN_GOI, TRAN_GIAY, TRAN_LOI = 150, 60 * 60, 3
NGHI_TOI_DA = 300          # khoảng lặng dài hơn 5 phút là đang chờ người, không tính vào 60 phút
KHOA_PHIEN = 60 * 60       # phiên im quá 60 phút thì nhả hồ sơ
HAN_SOAT = 24 * 3600
TEP_HE_THONG = {"trang-thai.md", "da-lam-ngoai.csv", "de-bai.md"}
TEP_KHOA = {"da-lam-ngoai.csv", "de-bai.md", "so-ho-so.csv"}
TEP_LUAT = {"claude.md", "claude.local.md", "agents.md", ".mcp.json"}
SO_CAI = ("da-lam-ngoai.csv", "de-bai.md")     # bản gốc ở agent-logs/, trong hồ sơ chỉ là bản sao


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
    """Chỉ canh các phiên mở trong Agent/. Phiên đã canh thì canh tới cùng, kể cả khi cwd đổi."""
    if re.fullmatch(r"[\w-]+", d.get("session_id", "")) and tep_phien(d["session_id"]).exists():
        return True
    return any(p and trong(duong_dan(p, "/"), AGENT) for p in (d.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")))


# ---------- trạng thái của harness, nằm trong agent-logs/ ----------
@contextlib.contextmanager
def khoa():
    LOGS.mkdir(exist_ok=True)
    with open(LOGS / ".khoa", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def doc_json(p, mac_dinh):
    return json.loads(p.read_text()) if p.exists() else mac_dinh


def ghi_json(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    tam = p.with_suffix(f".{os.getpid()}.tam")
    tam.write_text(json.dumps(x, ensure_ascii=False, indent=1))
    os.replace(tam, p)


def ghi_tep(p, s):
    """Thay hẳn tệp chứ không ghi xuyên qua symlink, vì code tự do có thể đã đặt symlink trong hồ sơ."""
    with tempfile.NamedTemporaryFile("w", dir=p.parent, prefix=".tam-", delete=False, newline="") as t:
        t.write(s)
    os.chmod(t.name, 0o644)
    os.replace(t.name, p)


def tep_phien(sid):
    return LOGS / "phien" / f"{sid}.json"


def tep_dem(ma):
    return LOGS / "ho-so" / f"{ma}.json"


def doc_phien(sid):
    return {"ho_so": None, "loai": None, "chi_doc": False, "de_bai": [], "luot": 0, "da_nhac": False, **doc_json(tep_phien(sid), {})}


def khoa_dem(ph, sid):
    """Đếm theo hồ sơ, hoặc theo phiên khi chưa có hồ sơ."""
    return ph["ho_so"] or f"phien-{sid}"


def doc_dem(ma):
    return doc_json(tep_dem(ma), {"goi": 0, "giay": 0, "lan_cuoi": 0, "loi": {}, "soat": None, "soat_tra_lai": 0, "code": None})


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


def phien_khac_giu(sid):
    """Mã các hồ sơ mà phiên khác đang mở để ghi."""
    t, kq = bay_gio().timestamp(), set()
    for p in (LOGS / "phien").glob("*.json"):
        k = doc_json(p, {})
        if p.stem != sid and not k.get("chi_doc") and not k.get("ket_thuc") and t - k.get("lan_cuoi", 0) < KHOA_PHIEN:
            kq.add(k.get("ho_so"))
    return kq


def gan_phien(sid, ma, loai):
    """Gắn phiên với hồ sơ. Phiên khác đang giữ thì phiên này chỉ được đọc. Gọi bên trong khoa()."""
    t, ban = bay_gio().timestamp(), ma in phien_khac_giu(sid)
    ph = doc_phien(sid)
    ph.update(ho_so=ma, loai=loai, chi_doc=ban, ket_thuc=False, lan_cuoi=t)
    ghi_json(tep_phien(sid), ph)
    return ph


# ---------- hồ sơ ----------
def folder_ho_so(ma):
    if ma and re.fullmatch(r"[A-Z]+-\d+", ma):
        # Đường dẫn phải là thật: code tự do có thể đã thay folder bằng symlink
        return next((p for p in HO_SO.glob(f"*/*/{ma}-*") if p.is_dir() and p.resolve() == p), None)


def tien_to(loai):
    return "".join(x[0] for x in loai.split("-")).upper() if "-" in loai else loai[:2].upper()


def tao_ho_so(loai, ten, muc_tieu=""):
    """Tạo hồ sơ mới, trả về mã."""
    ten = re.sub(r"[^a-z0-9]+", "-", khong_dau(ten).lower()).strip("-")[:40].strip("-") or "viec"
    so = max([int(p.name.split("-")[1]) for p in HO_SO.glob(f"*/*/{tien_to(loai)}-*")], default=0) + 1
    ma = f"{tien_to(loai)}-{so:04d}"
    f = HO_SO / f"{bay_gio():%Y/%m}" / f"{ma}-{ten}"
    (f / "ben-ngoai").mkdir(parents=True)
    ghi_tep(f / "trang-thai.md", f"ma: {ma}\ntrang-thai: dang-lam\n---\nMục tiêu: {muc_tieu}\nRàng buộc:\nĐã xong:\nQuyết định và lý do:\nCòn lại:\n")
    return ma


def mo_tu_dong(sid):
    """Mở hồ sơ loại chung cho phiên, đặt tên theo lời người dùng. Gọi bên trong khoa()."""
    ph = doc_phien(sid)
    loi = che(" ".join(ph["de_bai"][-1][1].split())) if ph["de_bai"] else "viec moi"
    ma = tao_ho_so("chung", " ".join(re.sub(r"\S*[/\\]\S*", " ", loi).split()[:8]), loi[:300])
    ph = gan_phien(sid, ma, "chung")
    f = folder_ho_so(ma)
    ghi_so(ma, f, "de-bai.md", "".join(f"## {g}\n{l}\n\n" for g, l in ph["de_bai"]))
    return f


def ghi_so(ma, f, ten, chu):
    """Thêm vào sổ gốc trong agent-logs/ rồi chép sang hồ sơ. Gọi bên trong khoa()."""
    goc = LOGS / "ho-so" / f"{ma}.{ten}"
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


def van_tay(f):
    """Vân tay của mọi tệp trong hồ sơ, trừ các tệp trạng thái."""
    return ma_bam([[str(p.relative_to(f)), os.readlink(p) if p.is_symlink() else hashlib.sha256(p.read_bytes()).hexdigest()]
                   for p in sorted(f.rglob("*")) if (p.is_symlink() or p.is_file()) and str(p.relative_to(f)) not in TEP_HE_THONG])


def cac_phieu(f):
    for p in sorted(p for p in f.glob("phieu-*.json") if p.is_file() and not p.is_symlink()):
        with contextlib.suppress(ValueError):
            x = json.loads(p.read_text())
            if isinstance(x, dict):
                yield p, x


# ---------- bảng phép ----------
def bang_phep():
    """[(mã, cấp, {loại việc}, hạn mức/ngày hoặc None)]. Dòng sai thì báo lỗi, và chan sẽ chặn."""
    kq = []
    for d in (CANH / "bang-phep").read_text().splitlines():
        d = d.split("#")[0].strip()
        if not d:
            continue
        ma, cap, loai, han = (c.strip() for c in d.split("|"))
        if cap not in ("R0", "R1", "R2", "R3"):
            raise ValueError(f"bang-phep: cấp sai ở dòng {d}")
        kq.append((ma, cap, {x.strip() for x in loai.split(",")}, None if han == "-" else han if han == "soat" else int(han)))
    return kq


AN_TOAN = re.compile(r"[\w\-./,:=@%+ ]", re.U)


def tach_lenh(lenh, cwd):
    """Trả về (tên script, tham số) nếu lệnh chỉ là một script trong cong-cu/, ngược lại None."""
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


def xep_cap(ma):
    """Cấp cho công cụ chưa có trong bảng. HOI: để Claude Code hỏi người dùng như bình thường. None: chặn."""
    if ma.startswith("web:") and ma != "web:?":
        return "HOI"
    if ma.startswith("mcp__"):
        ten = re.sub(r"([a-z])([A-Z])", r"\1_\2", ma.split("__")[-1]).lower().replace("-", "_")
        return "HOI" if re.match(DOC_MCP, ten) and not re.search(LUON_R3, ten.split("_", 1)[0]) else "R3"


def tra_bang(ma, loai):
    for m, cap, ds, han in bang_phep():
        if (m == ma or (m.endswith(":*") and ma.startswith(m[:-1]))) and ("tất cả" in ds or loai in ds):
            return cap, han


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
    # Không chạy gì theo cấu hình của repo con mà code tự do có thể tạo trong hồ sơ
    return subprocess.run(["git", "-C", str(GOC), "-c", "core.fsmonitor=false", "-c", "submodule.recurse=false",
                           "-c", "diff.ignoreSubmodules=all", "-c", "core.quotepath=off", *a], capture_output=True, text=True, **k)


def tep_nhat_ky():
    return NHAT_KY / f"{bay_gio():%Y-%m-%d}.jsonl"


def ghi_nhat_ky(d, quyet, cap=None, ket_qua=None, ly_do=None, duyet=None):
    ph = doc_phien(d["session_id"])
    ma, x = ph["ho_so"], doc_dem(khoa_dem(ph, d["session_id"]))
    dong = {"gio": bay_gio().isoformat(timespec="seconds"), "phien": d["session_id"], "ho_so": ma,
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
            return True
    except OSError:
        return False


# ---------- mục lục và sổ ----------
def tao_muc_luc():
    if HO_SO.resolve() != HO_SO or not HO_SO.is_dir():
        return
    ra = ["# Mục lục (script tạo, đừng sửa tay)", "", "| Thẻ | Mô tả | Mở khi | Hạn rà |", "|---|---|---|---|"]
    for p in sorted(THE.rglob("*.md")):
        h = dau_tep(p)
        ra.append(f"| {p.relative_to(THE).with_suffix('')} | {h.get('mo-ta', '')} | {h.get('mo-khi', '')} | {h.get('han-ra', '')} |")
    ra += ["", "| Tệp nguồn | Nội dung |", "|---|---|"]
    for p in sorted((AGENT / "tri-thuc" / "nguon").rglob("*")):
        if p.is_file() and p.name != ".gitkeep":
            dau = ""
            if p.suffix.lower() in (".md", ".txt", ".csv"):
                with open(p, errors="replace") as t:
                    dau = next((d.strip("# \n") for d in t if d.strip()), "")[:120].replace("|", "/")
            ra.append(f"| nguon/{p.relative_to(AGENT / 'tri-thuc' / 'nguon')} | {dau} |")
    ghi_tep(AGENT / "tri-thuc" / "muc-luc.md", "\n".join(ra) + "\n")
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["ma", "trang-thai", "han", "folder"])
    for p in sorted(HO_SO.glob("*/*/*/trang-thai.md")):
        h = dau_tep(p)
        w.writerow([h.get("ma", ""), h.get("trang-thai", ""), h.get("han", ""), p.parent.relative_to(HO_SO)])
    ghi_tep(HO_SO / "so-ho-so.csv", f.getvalue())


def in_ho_so(ma, loai):
    """Luật của loại việc, bài học còn hạn và trạng thái: thứ model cần khi mở hoặc quay lại một việc."""
    f, nay = folder_ho_so(ma), f"{bay_gio():%Y-%m-%d}"
    bai = [d for d in (AGENT / "bai-hoc.md").read_text().splitlines()
           if d.startswith("[") and not ((m := re.search(r"hạn (\d{4}-\d\d-\d\d)", d)) and m[1] < nay)]
    return "\n".join([f"## Luật: viec/{loai}/CLAUDE.md", (AGENT / "viec" / loai / "CLAUDE.md").read_text().strip(), "",
                      *(["## Bài học còn hạn", *bai, ""] if bai else []),
                      f"## Trạng thái: {f.relative_to(AGENT)}/trang-thai.md", (f / "trang-thai.md").read_text().strip()])


# ---------- chạy code tự do trong sandbox ----------
def file_quyen(goc):
    """Nội dung Agent/.claude/settings.local.json cho bản đặt ở goc."""
    s = (Path(goc) / "canh-giu" / "file-quyen.json").read_text().replace("{GOC}", str(goc))
    return s.replace('"{SKILL}"', ", ".join(json.dumps(str(p)) for p in NOI_SKILL))


def sandbox_con_nguyen():
    """Sandbox còn đúng như khung và chặn hết mạng. Có mạng thì code tự do sẽ gửi được dữ liệu ra ngoài."""
    that = AGENT / ".claude" / "settings.local.json"
    if not that.is_file():
        return False
    x, mau = json.loads(that.read_text()), json.loads(file_quyen(GOC))
    # Chỉ được khác ở danh sách công cụ người dùng đã chọn "đừng hỏi lại"
    if any(x.get(k) != v for k, v in mau.items() if k != "permissions") or x.get("disableAllHooks") \
            or not set(mau["permissions"]["deny"]) <= set(x.get("permissions", {}).get("deny", [])):
        return False
    s = x["sandbox"]
    return s["enabled"] and s["failIfUnavailable"] and not s["network"]["allowedDomains"] and "*" in s["network"]["deniedDomains"]


def luu_truoc_code(khoa_d, f):
    """Lưu điểm khôi phục của hồ sơ và cho-duyet/. Trả về lý do nếu không lưu được. Gọi bên trong khoa()."""
    if not (GOC / ".git").exists():
        return "chưa có git nên không có điểm khôi phục, người dùng cần chạy lại bộ cài"
    noi = [x for x in ("Agent/ho-so", "Agent/cho-duyet") if git("ls-files", "--", x).stdout or any((GOC / x).rglob("*"))]
    if (r := git("add", "-A", "-f", "--", *noi)).returncode or \
            (git("diff", "--cached", "--quiet", "--", *noi).returncode and (r := git("commit", "-qm", f"Trước khi chạy code ({khoa_d[:14]})", "--", *noi)).returncode):
        return "không lưu được điểm khôi phục: " + (r.stderr or r.stdout).strip()[:200]
    x = doc_dem(khoa_d)
    x["code"] = {"luc": bay_gio().timestamp(), "folder": str(f.relative_to(GOC)) if f else None, "xong": False}
    ghi_json(tep_dem(khoa_d), x)


def don_sau_code(sid, khoa_d):
    """Sandbox chỉ khoá được ngoài ho-so/ và cho-duyet/. Hàm này lo phần bên trong: khôi phục chỗ code không được đụng.
    Không xoá dữ liệu: thứ bị gỡ nằm ở agent-logs/cach-ly/. Trả về các việc đã làm. Gọi bên trong khoa()."""
    x, ma = doc_dem(khoa_d), khoa_d
    if not x["code"]:
        return []
    bao, luc, rel = [], x["code"]["luc"], x["code"]["folder"]
    f, kho = GOC / rel if rel else None, LOGS / "cach-ly" / f"{bay_gio():%Y%m%d-%H%M%S}-{os.getpid()}"

    def cat(p, chep=False):
        dich = kho / p.relative_to(AGENT)
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dich, follow_symlinks=False) if chep else os.rename(p, dich)

    # Folder gốc hoặc folder hồ sơ bị đổi tên, xoá, thay bằng symlink
    for p in (HO_SO, *(reversed([q for q in f.parents if HO_SO in q.parents]) if f else ()), *([f] if f else ()), CHO_DUYET):
        if p.is_symlink() or not p.is_dir():
            if os.path.lexists(p):
                cat(p)
            p.mkdir()
            git("checkout", "HEAD", "--", str(p.relative_to(GOC)))
            bao.append(f"khôi phục folder {p.relative_to(AGENT)}")
    # Symlink trỏ ra ngoài, tệp luật, repo con
    for goc in (HO_SO, CHO_DUYET):
        for cha, ds, ts in os.walk(goc):
            for ten in ds + ts:
                p = Path(cha) / ten
                if p.is_symlink() and not trong(p.resolve(), AGENT):
                    p.unlink()
                    bao.append(f"gỡ symlink {p.relative_to(AGENT)}")
                elif ten.lower() in TEP_LUAT | {".claude", ".git"}:
                    cat(p)
                    bao.append(f"gỡ {p.relative_to(AGENT)}, tên này không được dùng trong hồ sơ")
            ds[:] = [d for d in ds if (Path(cha) / d).is_dir()]
    # Hồ sơ khác bị sửa hoặc xoá, trừ hồ sơ mà phiên khác đang làm
    giu = phien_khac_giu(sid)
    for d in git("status", "--porcelain", "-z", "-uno", "--no-renames", "--", "Agent/ho-so").stdout.split("\0"):
        p, m = GOC / d[3:], re.match(r"Agent/ho-so/\d+/\d+/([A-Z]+-\d+)-", d[3:])
        if not d or (f and trong(p, f)) or p == HO_SO / "so-ho-so.csv" or (m and m[1] in giu):
            continue
        if os.path.lexists(p):
            cat(p, chep=True)
        git("checkout", "HEAD", "--", d[3:])
        bao.append(f"khôi phục {p.relative_to(AGENT)}, thuộc hồ sơ khác")
    # Code tự tạo folder hồ sơ đúng kiểu: nhận luôn làm hồ sơ của phiên
    if not f and not bao:
        for p in HO_SO.glob("*/*/CH-*-*"):
            if p.is_dir() and not p.is_symlink() and re.match(r"CH-\d+-", p.name) and p.lstat().st_ctime >= luc - 1 \
                    and not git("ls-files", "--", str(p.relative_to(GOC))).stdout:
                gan_phien(sid, re.match(r"CH-\d+", p.name)[0], "chung")
                f = p
                break
    # Tệp code làm ra ở gốc Agent/ hoặc ngay trong ho-so/: đưa vào hồ sơ, chưa có hồ sơ thì mở. Vừa có chuyện lạ thì cất đi
    la = bool(bao)
    roi = [p for p in AGENT.iterdir() if p.name not in (".claude", "ho-so", "cho-duyet", "tri-thuc", "viec", "cong-cu")] + \
          [p for p in HO_SO.iterdir() if not re.fullmatch(r"\d{4}|so-ho-so\.csv|\.gitkeep", p.name)]
    for p in roi:
        if p.lstat().st_ctime < luc - 1 or git("ls-files", "--", str(p.relative_to(GOC))).stdout:
            continue
        if p.is_symlink() or p.name.startswith(".") or p.name == "__pycache__" or p.name.lower() in TEP_LUAT or la:
            cat(p)
            continue
        f = f or mo_tu_dong(sid)
        dich = f / p.name
        if dich.is_file():
            cat(dich, chep=True)
        elif dich.exists():
            cat(p)
            continue
        os.rename(p, dich)
        bao.append(f"đã chuyển {p.name} vào {f.relative_to(AGENT)}/")
    # Sổ luôn lấy từ bản gốc
    for ten in SO_CAI if f and not khoa_d.startswith("phien-") else ():
        goc = LOGS / "ho-so" / f"{ma}.{ten}"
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
            "UserPromptSubmit": h("ghi-vet"), "SubagentStart": h("ghi-vet"), "SubagentStop": h("ghi-vet"),
            "Stop": h("kiem-xong"), "SessionStart": h("bao-tri", timeout=60), "SessionEnd": h("bao-tri")}
