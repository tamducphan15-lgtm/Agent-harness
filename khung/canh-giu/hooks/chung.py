"""Phần dùng chung của bốn hook và các lệnh trong canh-giu/lenh."""
import contextlib, csv, datetime as dt, fcntl, hashlib, json, os, re, subprocess, sys, unicodedata
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
AGENT, CANH, LOGS = GOC / "Agent", GOC / "canh-giu", GOC / "agent-logs"
HO_SO, CHO_DUYET, CONG_CU = AGENT / "ho-so", AGENT / "cho-duyet", AGENT / "cong-cu"
THE, NHAT_KY = AGENT / "tri-thuc" / "the", LOGS / "nhat-ky"

TRAN_GOI, TRAN_GIAY, TRAN_LOI = 150, 60 * 60, 3
NGHI_TOI_DA = 300          # khoảng lặng dài hơn 5 phút là đang chờ người, không tính vào 60 phút
KHOA_PHIEN = 60 * 60       # phiên im quá 60 phút thì nhả hồ sơ
HAN_SOAT = 24 * 3600
TEP_HE_THONG = {"trang-thai.md", "da-lam-ngoai.csv", "de-bai.md"}
TEP_KHOA = {"da-lam-ngoai.csv", "de-bai.md", "so-ho-so.csv"}
TEP_LUAT = {"claude.md", "claude.local.md", "agents.md", ".mcp.json"}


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


def tep_phien(sid):
    return LOGS / "phien" / f"{sid}.json"


def tep_dem(ma):
    return LOGS / "ho-so" / f"{ma}.json"


def doc_phien(sid):
    return doc_json(tep_phien(sid), {"ho_so": None, "loai": None, "chi_doc": False, "de_bai": []})


def doc_dem(ma):
    return doc_json(tep_dem(ma), {"goi": 0, "giay": 0, "lan_cuoi": 0, "loi": {}, "tra_lai": 0,
                                  "da_chay": {}, "soat": None, "soat_tra_lai": 0, "tinh": []})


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


def gan_phien(sid, ma, loai):
    """Gắn phiên với hồ sơ. Phiên khác đang giữ thì phiên này chỉ được đọc. Gọi bên trong khoa()."""
    t, ban = bay_gio().timestamp(), False
    for p in (LOGS / "phien").glob("*.json"):
        k = doc_json(p, {})
        if p.stem != sid and k.get("ho_so") == ma and not k.get("chi_doc") and not k.get("ket_thuc") \
                and t - k.get("lan_cuoi", 0) < KHOA_PHIEN:
            ban = True
    ph = doc_phien(sid)
    ph.update(ho_so=ma, loai=loai, chi_doc=ban, ket_thuc=False, lan_cuoi=t)
    ghi_json(tep_phien(sid), ph)
    return ph


# ---------- hồ sơ ----------
def folder_ho_so(ma):
    if ma and re.fullmatch(r"[A-Z]+-\d+", ma):
        return next(iter(HO_SO.glob(f"*/*/{ma}-*")), None)


def dau_tep(p):
    """Các dòng 'khoá: giá trị' ở đầu tệp, tới dòng ---."""
    kq = {}
    if not p.exists():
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
    return ma_bam([[str(p.relative_to(f)), hashlib.sha256(p.read_bytes()).hexdigest()]
                   for p in sorted(f.rglob("*")) if p.is_file() and str(p.relative_to(f)) not in TEP_HE_THONG])


def cac_phieu(f):
    for p in sorted(f.glob("phieu-*.json")):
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
        kq.append((ma, cap, {x.strip() for x in loai.split(",")}, None if han == "-" else int(han)))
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
        return f"script:{t[0]}" if t else "Bash tự do"
    if tool == "Skill":
        return f"skill:{inp.get('skill', '')}"
    if tool == "WebFetch":
        m = re.match(r"https?://([^/:?#@\\]+)(?::\d+)?(?:[/?#]|$)", inp.get("url", ""))
        return f"web:{m[1].lower() if m else '?'}"
    if tool in ("Agent", "Task"):
        return f"agent:{inp.get('subagent_type', '')}"
    return tool


def tra_bang(ma, loai):
    for m, cap, ds, han in bang_phep():
        if m == ma and ("tất cả" in ds or loai in ds):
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
    return subprocess.run(["git", "-C", str(GOC), *a], capture_output=True, text=True, **k)


def tep_nhat_ky():
    return NHAT_KY / f"{bay_gio():%Y-%m-%d}.jsonl"


def ghi_nhat_ky(d, quyet, cap=None, ket_qua=None, ly_do=None, duyet=None):
    ma = doc_phien(d["session_id"])["ho_so"]
    x = doc_dem(ma) if ma else {"goi": 0, "giay": 0}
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
    ra = ["# Mục lục (script tạo, đừng sửa tay)", "", "| Thẻ | Mô tả | Mở khi | Hạn rà |", "|---|---|---|---|"]
    for p in sorted(THE.rglob("*.md")):
        h = dau_tep(p)
        ra.append(f"| {p.relative_to(THE).with_suffix('')} | {h.get('mo-ta', '')} | {h.get('mo-khi', '')} | {h.get('han-ra', '')} |")
    (AGENT / "tri-thuc" / "muc-luc.md").write_text("\n".join(ra) + "\n")
    with open(HO_SO / "so-ho-so.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ma", "trang-thai", "han", "folder"])
        for p in sorted(HO_SO.glob("*/*/*/trang-thai.md")):
            h = dau_tep(p)
            w.writerow([h.get("ma", ""), h.get("trang-thai", ""), h.get("han", ""), p.parent.relative_to(HO_SO)])


def in_ho_so(ma, loai):
    """Luật của loại việc, bài học còn hạn và trạng thái: thứ model cần khi mở hoặc quay lại một việc."""
    f, nay = folder_ho_so(ma), f"{bay_gio():%Y-%m-%d}"
    bai = [d for d in (AGENT / "bai-hoc.md").read_text().splitlines()
           if d.startswith("[") and not ((m := re.search(r"hạn (\d{4}-\d\d-\d\d)", d)) and m[1] < nay)]
    return "\n".join([f"## Luật: viec/{loai}/CLAUDE.md", (AGENT / "viec" / loai / "CLAUDE.md").read_text().strip(), "",
                      *(["## Bài học còn hạn", *bai, ""] if bai else []),
                      f"## Trạng thái: {f.relative_to(AGENT)}/trang-thai.md", (f / "trang-thai.md").read_text().strip()])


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
