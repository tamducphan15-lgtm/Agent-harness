"""Bốn việc giao cho code, vì chữ không bảo đảm được: hỏi trước khi gửi, ghi sổ việc đã gửi, chặn luật có khoá, chụp lại folder.
Claude Code gọi tệp này ở từng sự kiện. Mọi thứ suy ra từ một sổ chỉ thêm dòng (so.jsonl), không có tệp trạng thái nào khác."""
import contextlib, datetime as dt, fcntl, hashlib, html, json, os, re, subprocess, sys, unicodedata, zipfile
from pathlib import Path

CANH = Path(__file__).resolve().parent
VIEC, SO, KHO = CANH.parent / "cong-viec", CANH / "so.jsonl", CANH / "kho.git"
gon = lambda s, n=160: " ".join(str(s).split())[:n]


# ---------- sổ ----------
def ghi(**x):
    with open(SO, "a") as f:            # một dòng một lần ghi: hai cửa sổ cùng ghi cũng không lẫn
        f.write(json.dumps({"luc": f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}", **x}, ensure_ascii=False) + "\n")


def doc_so():
    if not SO.exists():
        return []
    with open(SO, "rb") as f:
        f.seek(max(0, SO.stat().st_size - 3_000_000))
        ra = []
        for d in f.read().decode("utf-8", "replace").splitlines():
            with contextlib.suppress(ValueError):          # dòng cụt vì tắt ngang
                ra.append(json.loads(d))
    return ra


def viec_da_lam(tu=""):
    """Các việc ra ngoài, cũ trước, mỗi việc một dòng chữ kèm nguyên văn máy chủ trả lời. Không đoán thay người đọc là thành công hay chưa."""
    viec = {}
    for x in doc_so():
        if x["buoc"] == "xin":
            viec[x["ma"]] = {**x, "tra": None, "sau": None}
        elif x["buoc"] in ("tra", "loi") and x["ma"] in viec:
            viec[x["ma"]]["tra"] = (x["buoc"], x["chu"])
        elif x["buoc"] in ("nho", "het", "mo"):           # điều đầu tiên xảy ra trong phiên đó, sau lệnh chưa có trả lời
            for v in viec.values():
                if v["phien"] == x["phien"] and not v["sau"]:
                    v["sau"] = x["buoc"]
    ra, can = [], khong_dau(tu).split()
    for v in viec.values():
        if v["tra"]:
            kq = ("máy chủ trả lời" if v["tra"][0] == "tra" else "BÁO LỖI") + f': "{gon(v["tra"][1], 260)}"'
        elif v["sau"] in ("nho", "het"):
            kq = "CHƯA CHẠY, người dùng không đồng ý"
        else:
            kq = "KHÔNG RÕ đã chạy chưa: máy tắt đúng lúc đó, hoặc cửa sổ khác đang chờ người dùng bấm"
        d = f"{v['luc'][:16]} | {v['cong_cu'].split('__')[-1]} | " + "; ".join(f"{k}: {gon(y)}" for k, y in v["vao"].items() if y) + f" | {kq} | lúc đó người dùng nhờ: \"{gon(v['nho'], 200)}\""
        if all(t in khong_dau(d) for t in can):
            ra.append(d)
    return ra


def khong_dau(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn")


# ---------- luật có khoá: nằm ngay trong LUAT.md, một chỗ cho cả người, AI và code đọc ----------
KIEU_CU = str.maketrans(dict(zip("áàảãạéèẻẽẹýỳỷỹỵ", ["óa", "òa", "ỏa", "õa", "ọa", "óe", "òe", "ỏe", "õe", "ọe", "úy", "ùy", "ủy", "ũy", "ụy"])))


def phang(s):
    s = re.sub(r"(?i)<(?:br|/?(?:p|div|li|tr|td|h\d))\b[^>]*>", " ", s)
    s = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]*>|[*_`]", "", s)))
    s = "".join(c for c in s if unicodedata.category(c) != "Cf").lower()            # ký tự không nhìn thấy
    s = re.sub(r"(?:o(?=[áàảãạéèẻẽẹ])|(?<!q)u(?=[ýỳỷỹỵ]))(\w)\b", lambda m: m[1].translate(KIEU_CU), s)        # xoá và xóa là một
    return " ".join(re.sub(r"(?<=\w)[-\u2010-\u2015](?=\w)", " ", s).split())


def cac_khoa(chu):
    """[(luật, kiểu, [cụm bị cấm] hoặc (khi có, phải có))]. Mẫu: [khoá: cấm "a", "b"] hoặc [khoá: có "a" thì phải có "b"] (thêm cách viết khác: , "c")."""
    ra = []
    for d in chu.splitlines():
        for k in re.findall(r"(?i)\[kh(?:oá|óa):\s*(.+?)\]", unicodedata.normalize("NFC", d)):
            cum = re.findall(r'["“”]([^"“”]+)["“”]', k)
            if k.lower().startswith("cấm") and cum:
                ra.append((d.strip("- "), "cấm", cum))
            elif len(cum) > 1:
                ra.append((d.strip("- "), "phải có", cum))
    return ra


def khoa_hong(chu):
    return [d.strip()[:150] for d in chu.splitlines() if re.search(r"\[khoa\b", khong_dau(d)) and not cac_khoa(d)]


def tep_luat():
    return [p for p in sorted(VIEC.rglob("LUAT.md"), key=lambda p: (len(p.parts), p)) if ".claude" not in p.parts]


def pham(chu):
    chu = phang(chu)
    co = lambda c: re.search(rf"(?<!\w){re.escape(phang(c))}(?!\w)", chu)
    return [luat for p in tep_luat() for luat, kieu, cum in cac_khoa(p.read_text(errors="replace"))
            if (any(map(co, cum)) if kieu == "cấm" else co(cum[0]) and not any(map(co, cum[1:])))]


# ---------- chụp lại folder ----------
def git(*a):
    return subprocess.run(["git", "--git-dir", str(KHO), "--work-tree", str(VIEC), "-c", "core.quotepath=off", "-c", "user.name=tro-ly", "-c", "user.email=tro-ly@localhost", *a],
                          capture_output=True, text=True, errors="replace", env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})


def chup(vi):
    """Chụp nếu có gì đổi. Chạy bao nhiêu lần, bị tắt ở đâu cũng được: lần sau chụp lại từ thứ đang có."""
    with open(CANH / ".khoa", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        if not (KHO / "HEAD").exists():
            git("init", "-q")
            (KHO / "info" / "exclude").write_text(".claude/settings*.json\n.DS_Store\n~$*\n")
        (KHO / "index.lock").unlink(missing_ok=True)        # đang giữ khoá ở trên, nên tệp này chỉ có thể là đồ sót
        git("add", "-A")
        if git("diff", "--cached", "--quiet").returncode:
            git("commit", "-qm", gon(vi, 80) or "chụp")


def sao_luu():
    """Mỗi ngày một tệp zip ở nơi người dùng chọn, giữ 14 bản. Chạy nền."""
    noi = noi_sao_luu()
    dich = noi / f"tro-ly-{dt.date.today()}.zip"
    if not noi.is_dir() or dich.exists():
        return
    tam = noi / f".dang-ghi-{os.getpid()}"
    with zipfile.ZipFile(tam, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        for p in [SO, *VIEC.rglob("*")]:
            if p.is_file():
                z.write(p, p.relative_to(CANH.parent))
    with zipfile.ZipFile(tam) as z:
        if z.testzip():
            return tam.unlink()
    tam.replace(dich)
    for p in sorted(noi.glob("tro-ly-????-??-??.zip"))[:-14]:
        p.unlink()


def noi_sao_luu():
    p = CANH / "noi-sao-luu"
    return Path(p.read_text().strip()) if p.is_file() and p.read_text().strip() else None


def loi_sao_luu():
    """Suy từ bản đang có thật, nên việc chạy nền có chết ở đâu cũng lộ ra."""
    if not (noi := noi_sao_luu()):
        return ""
    if ban := sorted(noi.glob("tro-ly-????-??-??.zip")):
        cu = (dt.date.today() - dt.date.fromisoformat(ban[-1].stem[7:])).days
        return f"Đã {cu} ngày chưa có bản sao lưu mới ở {noi}. Báo người dùng, có thể quên cắm ổ." if cu > 3 else ""
    return f"Chưa có bản sao lưu nào ở {noi}. Báo người dùng nếu lần mở sau vẫn vậy."


# ---------- các sự kiện ----------
DOC = re.compile(r"get|list|search|read|find|fetch|query|view|download|lookup|check|describe|count")
NANG = set("send forward reply create update delete remove trash archive move add set write post publish pay transfer refund invite share cancel submit execute run replace book and or then".split())


def ra_ngoai(cong_cu):
    """Công cụ của ứng dụng đã nối mà không chắc là chỉ đọc. Phân vân thì coi như có ghi, có gửi."""
    if not cong_cu.startswith("mcp__"):
        return False
    tu = re.sub(r"([a-z])([A-Z])", r"\1_\2", cong_cu.split("__")[-1]).lower().replace("-", "_").split("_")
    return bool(set(tu) & NANG) or not any(DOC.fullmatch(t) for t in tu)


def chu_trong(x):
    return "\n".join(map(chu_trong, x.values() if isinstance(x, dict) else x)) if isinstance(x, (dict, list)) else str(x)


def truoc_lenh(d):
    ten, vao = d["tool_name"], d.get("tool_input") or {}
    if ten in ("Write", "Edit") and Path(vao.get("file_path", "")).name == "LUAT.md":          # gỡ khoá là việc của người
        p = Path(d["cwd"], vao["file_path"])
        cu = p.read_text(errors="replace") if p.is_file() else ""
        moi = vao["content"] if ten == "Write" else cu.replace(vao["old_string"], vao["new_string"], -1 if vao.get("replace_all") else 1)
        mat = [k for k in cac_khoa(cu) if k[1:] not in [m[1:] for m in cac_khoa(moi)]]
        return ("ask", "Gỡ hoặc đổi luật đang khoá:\n" + "\n".join(k[0] for k in mat)) if mat else (None, "")
    if not ten.startswith("mcp__"):
        return None, ""
    if not ra_ngoai(ten):       # tải địa chỉ web tuỳ ý cũng là một đường đưa dữ liệu ra, để ứng dụng tự hỏi
        return (None if re.search(r"fetch|url|web|brows", ten.split("__")[-1].lower()) else "allow"), ""
    if loi := pham(chu_trong(vao)):
        return "deny", "phạm luật có khoá: " + "; ".join(loi) + ". Viết lại cho đúng luật rồi gọi lại ngay"
    ma = hashlib.sha256(json.dumps([ten, vao], sort_keys=True).encode()).hexdigest()
    ds = doc_so()
    hom_kia = f"{dt.datetime.now() - dt.timedelta(days=2):%Y-%m-%d %H:%M:%S}"
    if any(x["buoc"] == "xin" and x.get("bam") == ma and x["luc"] > hom_kia and any(y["buoc"] == "tra" and y["ma"] == x["ma"] for y in ds) for x in ds):
        return "deny", "đã chạy y hệt lệnh này rồi. Xem ../canh-giu/so. Người dùng muốn làm lần nữa thì nội dung phải nói rõ là lần hai"
    ghi(buoc="xin", ma=d["tool_use_id"], bam=ma, phien=d["session_id"], cong_cu=ten, vao=vao, nho=next((x["chu"] for x in reversed(ds) if x["buoc"] == "nho" and x["phien"] == d["session_id"]), ""))
    dia_chi = set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", chu_trong(vao).lower()))
    gan = [x for x in viec_da_lam()[:-1] if x[:16] > hom_kia[:16] and any(e in x.lower() for e in dia_chi)][-3:]
    return "ask", "Việc này ra khỏi máy bạn và có thể không rút lại được." + "".join(f"\nLƯU Ý, hai ngày qua đã có: {gon(x, 420)}" for x in gan)


def sau_lenh(d, loi):
    if ra_ngoai(d["tool_name"]):
        kq = d.get("error") if loi else d.get("tool_response")
        kq = kq if isinstance(kq, str) else "\n".join(str(x.get("text", x)) for x in kq) if isinstance(kq, list) and all(isinstance(x, dict) for x in kq) else json.dumps(kq, ensure_ascii=False)
        ghi(buoc="loi" if loi else "tra", ma=d["tool_use_id"], phien=d["session_id"], chu=kq[:1500])


def mo_phien(d):
    chup("mở phiên")
    if noi_sao_luu():
        subprocess.Popen([sys.executable, "-B", __file__, "sao-luu"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ds, ra = doc_so(), [f"Bây giờ là {dt.datetime.now():%H:%M ngày %d/%m/%Y}."]
    con = [p for p in tep_luat() if p.parent != VIEC]
    chu = "\n\n".join(f"[{p.parent.relative_to(VIEC)}/]\n{p.read_text(errors='replace').strip()}" for p in con)
    if con:
        ra.append("Luật riêng của từng việc, chỉ áp dụng khi làm việc đó:\n" + chu if len(chu) < 30000 else "Trước khi làm việc nào, đọc luật của việc đó: " + ", ".join(str(p.relative_to(VIEC)) for p in con))
    ra.append("Sổ việc đã làm ra ngoài, code ghi (tìm thêm: ../canh-giu/so \"từ khoá\"):\n" + ("\n".join("- " + x for x in viec_da_lam()[-12:]) or "- chưa từng gửi hay tạo gì"))
    cuoi = {}
    for x in ds:
        if x["buoc"] in ("nho", "het", "nhac"):
            cuoi[x["phien"]] = x
    for x in [x for p, x in cuoi.items() if x["buoc"] == "nho" and p != d["session_id"]][-2:]:
        ra.append(f"Lượt này chưa trả lời xong, máy có thể đã tắt ngang, hoặc cửa sổ khác đang làm ({x['luc'][:16]}). Người dùng nhờ: \"{gon(x['chu'], 600)}\"")
        ghi(buoc="nhac", phien=x["phien"])
    ghi(buoc="mo", phien=d["session_id"])
    if x := loi_sao_luu():
        ra.append(x)
    if hong := [k for p in tep_luat() for k in khoa_hong(p.read_text(errors="replace"))]:
        ra.append("Dòng khoá viết sai mẫu nên KHÔNG chặn được gì, báo người dùng và sửa: " + "; ".join(hong))
    print("\n\n".join(ra))


def main():
    if sys.argv[1:] == ["sao-luu"]:
        return sao_luu()
    d = json.load(sys.stdin)
    sk = d["hook_event_name"]
    if sk == "PreToolUse":
        q, ly = truoc_lenh(d)
        if q:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": sk, "permissionDecision": q, "permissionDecisionReason": ly}}, ensure_ascii=False))
    elif sk.startswith("PostToolUse"):
        sau_lenh(d, sk.endswith("Failure"))
    elif sk == "UserPromptSubmit":
        chup(d["prompt"])
        ghi(buoc="nho", phien=d["session_id"], chu=d["prompt"][:3000])
    elif sk == "Stop":
        ghi(buoc="het", phien=d["session_id"])
    elif sk == "SessionStart":
        mo_phien(d)


if __name__ == "__main__":
    main()
