"""Những việc giao cho code, vì lời dặn không bảo đảm được: cổng gửi ra ngoài, sổ, quy định có khoá, bản chụp folder, mục lục, đường dẫn nguồn, dọn cuối lượt.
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


def doc_so(het=False):
    """Bình thường chỉ đọc 3 MB cuối cho nhanh. Tra cứu thì đọc hết, kẻo việc cũ bị nói là chưa từng có."""
    if not SO.exists():
        return []
    with open(SO, "rb") as f:
        f.seek(0 if het else max(0, SO.stat().st_size - 3_000_000))
        ra = []
        for d in f.read().decode("utf-8", "replace").splitlines():
            with contextlib.suppress(ValueError):          # dòng cụt vì tắt ngang
                ra.append(json.loads(d))
    return ra


def viec_da_lam(tu="", het=False):
    """Các việc ra ngoài, cũ trước, mỗi việc một dòng chữ kèm nguyên văn máy chủ trả lời. Không đoán thay người đọc là thành công hay chưa."""
    viec = {}
    for x in doc_so(het):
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


def chuyen_cu(tu="", het=False, day_du=False):
    """Các lần nhờ trước và câu trả lời, cũ trước. Tìm trong cả câu trả lời, kể cả phần không in ra."""
    ra, mo, can = [], {}, khong_dau(tu).split()
    for x in doc_so(het):
        if x["buoc"] == "nho":
            if x["phien"] in mo and not mo[x["phien"]][2]:          # nhắn thêm khi máy đang làm dở
                mo[x["phien"]][2] = ["(không có câu trả lời riêng, xem lần nhờ kế tiếp của phiên đó)"]
            mo[x["phien"]] = [x["luc"][:16], x["chu"], []]
            ra.append(mo[x["phien"]])
        elif x["buoc"] == "het" and x["phien"] in mo:
            mo[x["phien"]][2].append(x.get("chu") or "(không ghi được câu trả lời)")          # một lần nhờ có thể được trả lời nhiều đợt
    ra = [(luc, nho, "\n\n".join(tra) or "(lượt này chưa trả lời xong)") for luc, nho, tra in ra]
    ra = [x for x in ra if all(k in khong_dau(" ".join(x)) for k in can)]
    return [f"## {luc}\nNhờ: {nho}\n\nTrả lời: {tra}\n" if day_du else f"{luc} | nhờ: \"{gon(nho, 400)}\" | trả lời: {gon(tra, 700)}" for luc, nho, tra in ra]


def khong_dau(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn")


# ---------- quy định có khoá: nằm ngay trong QUY-DINH.md, một chỗ cho cả người, AI và code đọc ----------
KIEU_CU = str.maketrans(dict(zip("áàảãạéèẻẽẹýỳỷỹỵ", ["óa", "òa", "ỏa", "õa", "ọa", "óe", "òe", "ỏe", "õe", "ọe", "úy", "ùy", "ủy", "ũy", "ụy"])))


def phang(s):
    s = re.sub(r"(?i)<(?:br|/?(?:p|div|li|tr|td|h\d))\b[^>]*>", " ", s)
    s = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]*>|[*_`]", "", s)))
    s = "".join(c for c in s if unicodedata.category(c) != "Cf").lower()            # ký tự không nhìn thấy
    s = re.sub(r"(?:o(?=[áàảãạéèẻẽẹ])|(?<!q)u(?=[ýỳỷỹỵ]))(\w)\b", lambda m: m[1].translate(KIEU_CU), s)        # xoá và xóa là một
    return " ".join(re.sub(r"(?<=\w)[-\u2010-\u2015](?=\w)", " ", s).split())


def cac_khoa(chu):
    """[(quy định, kiểu, [cụm bị cấm] hoặc (khi có, phải có))]. Mẫu: [khoá: cấm "a", "b"] hoặc [khoá: có "a" thì phải có "b"] (thêm cách viết khác: , "c")."""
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


def tep_quy_dinh():
    return [p for p in sorted(VIEC.rglob("QUY-DINH.md"), key=lambda p: (len(p.parts), p)) if ".claude" not in p.parts]


def pham(chu):
    chu = phang(chu)
    co = lambda c: re.search(rf"(?<!\w){re.escape(phang(c))}(?!\w)", chu)
    return [dong for p in tep_quy_dinh() for dong, kieu, cum in cac_khoa(p.read_text(errors="replace"))
            if (any(map(co, cum)) if kieu == "cấm" else co(cum[0]) and not any(map(co, cum[1:])))]


# ---------- chụp lại folder ----------
def git(*a):
    return subprocess.run(["git", "--git-dir", str(KHO), "--work-tree", str(VIEC), "-c", "core.quotepath=off", "-c", "user.name=tro-ly", "-c", "user.email=tro-ly@localhost", *a],
                          cwd=VIEC, capture_output=True, text=True, errors="replace", env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})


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


def nhac_don():
    """Tệp sinh ra trong lượt này mà để sai chỗ. Chỉ xét tệp chưa có trong bản chụp đầu lượt, nên tệp sẵn có của người dùng không bị nhắc."""
    moi = [Path(x) for x in git("ls-files", "--others", "--exclude-standard", "-z").stdout.split("\0") if x]
    moi = [p for p in moi if not {"_skill", "_du-lieu", "_tha-vao-day", "luu-tru"} & set(p.parts)]
    ma = [str(p) for p in moi if p.suffix.lower() in (".sh", ".py", ".js", ".tmp")]
    lac = [str(p) for p in moi if p.parent == Path("_du-an") and str(p) not in ma and p.name != MUC_LUC]
    ra = []
    if ma:
        ghi(buoc="tam", y=ma)
        ra.append(f"Tệp lệnh hoặc tệp trung gian mới để trong cong-viec: {', '.join(ma[:20])}. Dùng xong rồi thì xoá. Người dùng nhờ làm ra nó, hoặc còn phải tự chạy nó, thì giữ.")
    if lac:
        ra.append(f"Tệp mới nằm thẳng trong _du-an: {', '.join(lac[:20])}. Chuyển vào _du-an/<tên việc>/ của nó, chưa có thì tạo kèm QUY-DINH.md.")
    return "\n".join(ra)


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


# ---------- địa chỉ người nhận ----------
DIA_CHI = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
NOI_DUNG = {"body", "subject", "message", "content", "text", "title", "description", "html", "note"}


def dia_chi(x):
    return set(DIA_CHI.findall(chu_trong(x).lower()))


def nguoi_nhan(vao):
    return dia_chi({k: v for k, v in vao.items() if k.lower() not in NOI_DUNG})


def trong_nha(chu=None):
    """Chỉ dòng ở QUY-DINH.md gốc mới tính."""
    chu = (VIEC / "QUY-DINH.md").read_text(errors="replace") if chu is None and (VIEC / "QUY-DINH.md").is_file() else chu or ""
    return set().union(*(dia_chi(d) for d in chu.splitlines() if d.lstrip("- *").lower().startswith("người trong nhà")), set())


def rac_windows(p):
    return p.name.endswith("Zone.Identifier")           # Windows tự sinh cạnh tệp tải về, không có nội dung


MUC_LUC, DAU_MUC_LUC = "_MUC-LUC.md", "<!-- Máy tự viết từ folder thật. Đừng sửa tay, lượt sau máy viết lại. -->"


def tep_nguon():
    return [p for p in sorted(VIEC.rglob("_du-lieu/**/*")) if p.is_file() and p.name[0] not in ".~" and "luu-tru" not in p.parts and not rac_windows(p) and p.name != MUC_LUC]


def dem_folder(tep, goc):
    """[(folder ngay dưới goc, số tệp)], tệp nằm thẳng trong goc xếp đầu."""
    dem = {}
    for p in tep:
        phan = p.relative_to(goc).parts
        dem[phan[0] if len(phan) > 1 else ""] = dem.get(phan[0] if len(phan) > 1 else "", 0) + 1
    return sorted(dem.items())


def cac_viec():
    """[(folder, chữ trong QUY-DINH.md)]. Việc nằm trong _du-an/. Bản trước để ngay ở gốc, vẫn nhận."""
    ra = []
    for p in sorted(p for p in VIEC.rglob("*") if p.is_dir()):
        phan = p.relative_to(VIEC).parts
        phan = phan[1:] if phan[0] == "_du-an" else phan
        if not phan or any(x[0] in "._" or x == "luu-tru" for x in phan):
            continue
        chu = (p / "QUY-DINH.md").read_text(errors="replace") if (p / "QUY-DINH.md").is_file() else ""
        if chu or len(phan) == 1:
            ra.append((p, chu))
    return ra


def dong_viec(p, chu):
    dau = lambda dat, thieu: next((d.strip("# ") for d in chu.splitlines() if dat(d)), thieu)
    o = [dau(str.strip, "chưa có QUY-DINH.md"), dau(lambda d: d.lower().startswith("khi nào"), ""), "" if re.search(r"(?ims)^#+[ \t]*nguồn\b(?:(?!^#).)*?^[ \t]*[-*][ \t]*\S", chu) else "chưa có mục Nguồn"]
    return f"- {p.relative_to(VIEC)}/: " + " | ".join(gon(x) for x in o if x)


def cach_rieng():
    """Cách làm và bộ kiểm của người dùng. Kỹ năng đã cài thì chỉ kể SKILL.md, không kể tài liệu kèm."""
    return [p for p in sorted(VIEC.rglob("_skill/**/*.md")) if p.relative_to(VIEC).parts[:2] != ("_skill", "mac-dinh") and p.name != MUC_LUC and not p.name.startswith(("ban-sua-", "gop-y"))
            and not any((c / "SKILL.md").is_file() and p != c / "SKILL.md" for c in p.parents if VIEC in c.parents)]


def dong_cach(p):
    return f"- {p.relative_to(VIEC)} " + " ".join(gon(d, 140) for d in p.read_text(errors="replace").splitlines()[:12] if re.match(r"(?i)(khi nào|thay cho|dựa trên|description)\s*:", d))


def san_pham(viec):
    """Thứ đã làm ra của một việc: mọi tệp trong đó, trừ nguồn, cách làm, bản cũ và tệp máy tự sinh."""
    return [p for p in sorted(viec.rglob("*")) if p.is_file() and p.name[0] not in ".~" and p.name not in ("QUY-DINH.md", MUC_LUC) and not {"_du-lieu", "_skill", "luu-tru"} & set(p.relative_to(viec).parts) and not rac_windows(p)]


def ke_tep(tep, goc):
    ra = [f"Tổng: {len(tep)} tệp. Không kể bản cũ trong `luu-tru/`.", "", "| Folder | Số tệp |", "|---|---|"]
    ra += [f"| {ten or '(để thẳng ở đây)'} | {n} |" for ten, n in dem_folder(tep, goc)]
    theo = {}
    for p in tep:
        theo.setdefault(p.parent, []).append(p)
    for cha, ds in sorted(theo.items()):
        ra += ["", f"## {cha.relative_to(goc) if cha != goc else '(để thẳng ở đây)'}", ""]
        ra += [f"- {p.name} ({p.stat().st_size / 1024:,.0f} KB, sửa {dt.datetime.fromtimestamp(p.stat().st_mtime):%d/%m/%Y})" for p in ds]
    return ra


def viet_muc_luc():
    """Mục lục của _du-lieu/, _du-an/, từng việc và _skill/, viết từ folder thật nên không lệch được."""
    def viet(goc, ten, than, co):
        """Không đổi gì thì không ghi. Chưa có gì để kể thì không tạo. Tệp trùng tên mà không phải của máy thì để yên."""
        dich = goc / MUC_LUC
        cu = dich.read_text(errors="replace") if dich.is_file() else ""
        moi = "\n".join([DAU_MUC_LUC, f"# Mục lục {ten}", "", *than]) + "\n"
        if (co or cu) and moi != cu and (not cu or cu.startswith(DAU_MUC_LUC)):
            dich.write_text(moi)
    nguon, viec, rieng = tep_nguon(), cac_viec(), cach_rieng()
    for goc in [p for p in VIEC.rglob("_du-lieu") if p.is_dir()]:
        tep = [p for p in nguon if goc in p.parents]
        viet(goc, "tài liệu", ke_tep(tep, goc), tep)
    dong = []
    for p, chu in viec:
        tep = san_pham(p)
        moi_nhat = f", sửa gần nhất {dt.datetime.fromtimestamp(max(x.stat().st_mtime for x in tep)):%d/%m/%Y}" if tep else ""
        dong.append(f"{dong_viec(p, chu)} | {len(tep)} tệp{moi_nhat}")
        if p.parent in (VIEC, VIEC / "_du-an"):          # việc con đã nằm trong mục lục của việc cha
            viet(p, "thứ đã làm ra", ke_tep(tep, p), tep)
    if (VIEC / "_du-an").is_dir():
        viet(VIEC / "_du-an", "các việc", [f"Tổng: {len(viec)} việc.", "", *dong], viec)
    if (VIEC / "_skill").is_dir():
        than = [f"Tổng: {len(rieng)} cách làm riêng.", "", "## Riêng", "", *(dong_cach(p) + ("" if ":" in dong_cach(p) or "kiem" in p.parts else "(chưa ghi khi nào dùng)") for p in rieng)]
        for nhom in ("quy-trinh", "ky-nang", "nguyen-ly"):
            than += ["", f"## Mặc định, {nhom}", ""] + [f"- {p.stem}: {gon(next(iter(p.read_text(errors='replace').splitlines()), '').strip('# '))}" for p in sorted((VIEC / "_skill" / "mac-dinh" / nhom).glob("*.md"))]
        viet(VIEC / "_skill", "cách làm", than, True)


DUONG_DAN = re.compile(r"`([^`\n]*_du-lieu/[^`\n]*)`")


def la_nguon(dong):
    """Dòng chỉ chỗ lấy số, không phải một quy định."""
    return bool(DUONG_DAN.search(dong)) or "ứng dụng `" in dong.lower()


def goc_cua(p):
    """Đường dẫn trong một tệp có thể tính từ cong-viec, hoặc từ folder nào chứa tệp đó."""
    return [c for c in p.parents if c == VIEC or VIEC in c.parents]


def nguon_mat():
    """[(tệp, đường dẫn)]: `_du-lieu/...` ghi trong quy định, cách làm riêng, tờ kiểm mà không còn trên folder thật."""
    return [(p, x) for p in [*tep_quy_dinh(), *cach_rieng()] if "luu-tru" not in p.parts
            for x in dict.fromkeys(DUONG_DAN.findall(p.read_text(errors="replace")))
            if not re.search(r"[<>*]|\.\.\.|…", x) and not any((c / x).exists() for c in goc_cua(p))]


def nguon_dang_dung():
    """Tệp được ghi làm nguồn ở một việc nào đó, trừ dòng ghi là không dùng."""
    return {c / x for p in tep_quy_dinh() if "luu-tru" not in p.parts for d in p.read_text(errors="replace").splitlines() if "không dùng" not in d.lower()
            for x in DUONG_DAN.findall(d) for c in goc_cua(p) if (c / x).is_file()}


def ma_cu(p):
    """Mã nội dung của tệp ngay trước khi nó biến mất, lấy từ kho bản chụp."""
    if VIEC not in p.parents:
        return ""
    ten = p.relative_to(VIEC)
    lan = git("log", "-1", "--no-renames", "--diff-filter=D", "--format=%H", "--", f":(literal){ten}").stdout.strip()
    return git("rev-parse", "--verify", "-q", f"{lan}~1:{ten}").stdout.strip() if lan else ""


def cho_moi(p, x):
    """Tệp nguồn duy nhất giống hệt từng byte tệp cũ, hoặc None. Phân vân thì None, để người chọn."""
    ma = {m for g in goc_cua(p) if (m := ma_cu(g / x))}
    if len(ma) != 1:
        return None
    ma = ma.pop()
    co = int(git("cat-file", "-s", ma).stdout or 0)
    giong = [q for q in tep_nguon() if co and q.stat().st_size == co and hashlib.sha1(b"blob %d\0" % co + q.read_bytes()).hexdigest() == ma]
    return giong[0] if len(giong) == 1 and "`" not in giong[0].name else None


def giu_nguon(phien):
    """Tệp nguồn chỉ đổi tên, đổi chỗ thì sửa đường dẫn trong mục Nguồn, không đụng chữ khác. Còn lại chỉ báo. Gọi sau chup(), để luôn có bản trước khi sửa. Mỗi phiên nghe mỗi chuyện một lần."""
    sua, mat = [], []
    for p, x in nguon_mat():
        q, chu = cho_moi(p, x), p.read_bytes().decode("utf-8", "surrogateescape")
        if q:
            y = str(q.relative_to(p.parent if p.parent in q.parents else VIEC))
            moi = re.sub(r"(?ims)^#+[ \t]*nguồn\b.*?(?=^#|\Z)", lambda m: m[0].replace(f"`{x}`", f"`{y}`"), chu)
            if moi != chu:
                p.write_bytes(moi.encode("utf-8", "surrogateescape"))
                sua.append(f"{p.relative_to(VIEC)}: {x} → {y}")
                if f"`{x}`" not in moi:          # còn thì là ở ngoài mục Nguồn, chỉ báo
                    continue
        mat.append(f"{p.relative_to(VIEC)} ghi {x}")
    da = {y for x in doc_so() if x["buoc"] == "nguon" and x["phien"] == phien for y in x["y"]}
    ra = []
    if sua:
        ra.append("Tệp nguồn đã đổi tên hoặc đổi chỗ, nội dung y nguyên. Máy đã sửa đường dẫn trong mục Nguồn, báo người dùng một câu:\n" + "\n".join("- " + x for x in sua))
    if moi := [x for x in mat if x not in da]:
        ghi(buoc="nguon", phien=phien, y=moi)
        ra.append("Nguồn ghi trong quy định, cách làm hoặc tờ kiểm mà không còn ở chỗ đó, và máy không tìm được đúng một tệp giống hệt. Tìm xem nó đổi thành tệp nào, hỏi người dùng rồi mới sửa đường dẫn. Đừng tự thay bằng tệp khác:\n" + "\n".join("- " + x for x in moi[:20]))
    return "\n\n".join(ra)


def co_chu(p, chu):
    with contextlib.suppress(OSError, zipfile.BadZipFile):
        if p.stat().st_size > 20_000_000:
            return False
        if p.suffix.lower() in (".xlsx", ".docx"):
            with zipfile.ZipFile(p) as z:
                return any(chu in z.read(n).decode("utf-8", "replace").lower() for n in z.namelist() if n.endswith((".xml", ".rels")))
        return chu in p.read_bytes().decode("utf-8", "replace").lower()
    return False


def tu_dau(e, ds):
    """Địa chỉ này lấy ở đâu ra, để người bấm khỏi phải tự nhớ."""
    if e in trong_nha():
        return "người trong nhà"
    if p := next((p for p in tep_nguon() if co_chu(p, e)), None):
        return f"có trong {p.name}"
    if any(x["buoc"] == "nho" and e in x["chu"].lower() for x in ds):
        return "bạn đã nhắn"
    if any(x["buoc"] == "thay" and e in x["dia_chi"] for x in ds):
        return "nằm trong thư hoặc ứng dụng vừa đọc"
    return "KHÔNG THẤY trong tài liệu, thư hay lời bạn. Kiểm kỹ trước khi bấm"


# ---------- mặc định và riêng ----------
def giu_mac_dinh():
    """Phần mặc định chỉ đổi khi cài bản mới. Tệp mặc định bị sửa, bị xoá thì trả lại. Tệp lạ lọt vào thì chuyển sang phần riêng, không bỏ."""
    goc, bao = CANH / "ban-goc", []
    if not goc.is_dir():
        return bao
    rieng = VIEC / "_skill" / "rieng"
    dung = {p.relative_to(goc): p.read_bytes() for p in goc.rglob("*") if p.is_file()}
    for t, b in dung.items():
        p = VIEC / t
        if not p.is_file() or p.read_bytes() != b:
            if p.is_file():
                rieng.mkdir(parents=True, exist_ok=True)
                (rieng / f"ban-sua-{t.name}").write_bytes(p.read_bytes())
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
            bao.append(f"{t.name} đã được trả lại như cũ" + (f", phần sửa cất ở _skill/rieng/ban-sua-{t.name}" if (rieng / f"ban-sua-{t.name}").is_file() else ""))
    for p in sorted((VIEC / "_skill" / "mac-dinh").rglob("*")):
        if p.is_file() and p.relative_to(VIEC) not in dung and p.name[0] != ".":
            rieng.mkdir(parents=True, exist_ok=True)
            p.replace(rieng / p.name if not (rieng / p.name).exists() else rieng / f"{p.stem}-{dt.datetime.now():%H%M%S}{p.suffix}")
            bao.append(f"{p.name} không thuộc phần mặc định, đã chuyển sang _skill/rieng/")
    return bao


def soat_ngay():
    """Chạy mỗi lần mở và lời nhờ đầu tiên của ngày mới. Người dùng nghe mỗi chuyện một lần. Trợ lý thì lần nào cũng được nhắc, tới khi chuyện đó được xử lý."""
    nay, co = dt.date.today(), []
    for p in tep_quy_dinh():
        for d in p.read_text(errors="replace").splitlines() if "luu-tru" not in p.parts else []:
            han = []
            for n, t, m in re.findall(r"(?:hết|đến|tới|hạn)\s+(?:ngày\s+)?(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", d.lower()):
                with contextlib.suppress(ValueError):
                    han.append(dt.date(int(m), int(t), int(n)))
            if d.lstrip().startswith("- ") and han and max(han) < nay:
                co.append(f"{'nguồn' if la_nguon(d) else 'quy định'} đã qua ngày ghi trong đó, ở {p.relative_to(VIEC)}: {gon(d.strip('- '), 200)}")
    for kiem in sorted(VIEC.rglob("_skill/kiem/*.md")):
        chu = kiem.read_text(errors="replace")
        co += [f"{p.name} đã đổi sau khi viết bộ kiểm {kiem.relative_to(VIEC)}" for p in tep_nguon() if p.name in chu and p.stat().st_mtime > kiem.stat().st_mtime + 86400]
    da = {y for x in doc_so() if x["buoc"] == "soat" for y in x["y"]}
    moi = [x for x in co if x not in da]
    ghi(buoc="soat", y=moi)
    ra = "Máy soát thấy, đọc kỹ chỗ đó trước khi dùng, đừng hứa với ai theo điều đã quá hạn:\n" + "\n".join("- " + x for x in co[:12]) if co else ""
    if moi:
        ra += "\nNgười dùng chưa biết: " + "; ".join(moi[:5]) + ". Cuối câu trả lời, báo họ một câu và hỏi muốn bỏ, gia hạn, hay sửa. Đừng tự sửa."
    return ra, [x for x in co if x not in moi]


def cho_gui_luon():
    """Lựa chọn "don't ask again" ở khung hỏi tiếng Anh ghi vào đây. Người dùng dễ bấm nhầm mà không biết là từ nay thư có thể đi thẳng."""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        phep = json.loads((VIEC / ".claude" / "settings.local.json").read_text()).get("permissions", {}).get("allow", [])
        return [x for x in phep if isinstance(x, str) and ra_ngoai(x.split("(")[0])]
    return []


def nhac_bao_tri(con):
    """Mỗi tuần nhắc nhiều nhất một lần, chỉ khi có gì đáng làm. con: điều đã báo ở lần soát trước mà vẫn chưa xử lý."""
    nay, ds = dt.datetime.now(), doc_so()
    if any(x["buoc"] == "nhac-bao-tri" and x["luc"] > f"{nay - dt.timedelta(days=7):%Y-%m-%d %H:%M:%S}" for x in ds):
        return []
    cu = lambda p: (nay - dt.datetime.fromtimestamp(p.stat().st_mtime)).days
    ra = ["vẫn chưa xử lý: " + x for x in con]
    for p in tep_quy_dinh():
        dong = [d for d in p.read_text(errors="replace").splitlines() if d.lstrip().startswith("- ") and not la_nguon(d)]
        if len(dong) > 40:
            ra.append(f"{p.relative_to(VIEC)} đã dài {len(dong)} quy định")
    if lau := sorted(p.name for p in nguon_dang_dung() if cu(p) > 180):          # chỉ nguồn đang dùng: kho có nhiều giấy tờ vốn không đổi
        ra.append(f"{len(lau)} nguồn đang dùng hơn sáu tháng chưa sửa: " + ", ".join(lau[:5]))
    if thieu := [p.name for p, chu in cac_viec() if "chưa có" in dong_viec(p, chu)]:
        ra.append(f"{len(thieu)} việc thiếu QUY-DINH.md hoặc mục Nguồn: " + ", ".join(thieu[:5]))
    if thieu := [p.name for p in cach_rieng() if "kiem" not in p.parts and ":" not in dong_cach(p)]:
        ra.append(f"{len(thieu)} cách làm riêng chưa ghi khi nào dùng: " + ", ".join(thieu[:5]))
    so = VIEC / "_skill" / "rieng" / "bao-tri.tsv"
    moc = dt.datetime.fromtimestamp(so.stat().st_mtime) if so.is_file() else None
    nho = [x["luc"] for x in ds if x["buoc"] == "nho" and (not moc or x["luc"] > f"{moc:%Y-%m-%d %H:%M:%S}")]
    if len(nho) >= 60 and nho[0] < f"{nay - dt.timedelta(days=30):%Y-%m-%d %H:%M:%S}":
        ra.append(f"đã {len(nho)} lần nhờ từ lần bảo trì trước, có thể rút ra cách làm riêng")
    if ra:
        ghi(buoc="nhac-bao-tri")
    return ra[:8]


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
    if ten in ("Write", "Edit") and Path(vao.get("file_path", "")).name == "QUY-DINH.md":          # gỡ khoá là việc của người
        p = Path(d["cwd"], vao["file_path"])
        cu = p.read_text(errors="replace") if p.is_file() else ""
        moi = vao["content"] if ten == "Write" else cu.replace(vao["old_string"], vao["new_string"], -1 if vao.get("replace_all") else 1)
        tuyet = lambda chu: [" ".join(d.strip("-* ").split()) for d in chu.splitlines() if "tuyệt đối" in d.lower()]
        noi = [f"Gỡ hoặc đổi quy định đang giữ chặt: {d}" for d in dict.fromkeys([*(k[0] for k in cac_khoa(cu) if k[1:] not in [m[1:] for m in cac_khoa(moi)]), *(d for d in tuyet(cu) if d not in tuyet(moi))])]
        if p.resolve() == VIEC / "QUY-DINH.md" and (them := trong_nha(moi) - trong_nha(cu)):
            noi.append("Thư cho các địa chỉ này từ nay gửi luôn, không hỏi bạn: " + ", ".join(sorted(them)))
        return ("ask", "\n".join(noi)) if noi else (None, "")
    if ten == "Bash":           # quyen.json bắt mọi lệnh chạy trong vùng cách ly: không mạng, không thấy tệp riêng, không ghi được vào phần canh
        return ("deny", "chỉ được chạy trong vùng cách ly") if vao.get("dangerouslyDisableSandbox") else ("allow", "")
    if not ten.startswith("mcp__"):
        return None, ""
    if not ra_ngoai(ten):       # tải địa chỉ web tuỳ ý cũng là một đường đưa dữ liệu ra, để ứng dụng tự hỏi
        return (None if re.search(r"fetch|url|web|brows", ten.split("__")[-1].lower()) else "allow"), ""
    if d.get("agent_id"):
        return "deny", "agent phụ không được gửi hay ghi gì ra ngoài. Trả kết quả về cho phiên chính"
    if loi := pham(chu_trong(vao)):
        return "deny", "phạm quy định có khoá: " + "; ".join(loi) + ". Viết lại cho đúng quy định rồi gọi lại ngay"
    ma = hashlib.sha256(json.dumps([ten, vao], sort_keys=True).encode()).hexdigest()
    ds = doc_so()
    hom_kia = f"{dt.datetime.now() - dt.timedelta(days=2):%Y-%m-%d %H:%M:%S}"
    if any(x["buoc"] == "xin" and x.get("bam") == ma and x["luc"] > hom_kia and any(y["buoc"] == "tra" and y["ma"] == x["ma"] for y in ds) for x in ds):
        return "deny", "đã chạy y hệt lệnh này rồi. Xem ../canh-giu/so. Người dùng muốn làm lần nữa thì nội dung phải nói rõ là lần hai"
    ghi(buoc="xin", ma=d["tool_use_id"], bam=ma, phien=d["session_id"], cong_cu=ten, vao=vao, nho=next((x["chu"] for x in reversed(ds) if x["buoc"] == "nho" and x["phien"] == d["session_id"]), ""))
    nhan = nguoi_nhan(vao)
    if nhan and nhan <= trong_nha():
        return "allow", ""
    the = ["Việc này ra khỏi máy bạn và không rút lại được."] + [f"{e}: {tu_dau(e, ds)}" for e in sorted(nhan)[:6]]
    the += [f"LƯU Ý, hai ngày qua đã có: {gon(x, 420)}" for x in [x for x in viec_da_lam()[:-1] if x[:16] > hom_kia[:16] and "| CHƯA CHẠY, người dùng không đồng ý |" not in x and any(e in x.lower() for e in nhan)][-3:]]
    chat = [gon(re.sub(r"\[kh.{1,3}:.*?\]", "", d.strip("-* ")), 160) for p in tep_quy_dinh() for d in p.read_text(errors="replace").splitlines() if "tuyệt đối" in d.lower()]
    return "ask", "\n".join(the + (["Quy định tuyệt đối của bạn: " + " / ".join(chat[:4])] if chat else []))


def nhac_ngay(su_kien, chu):
    """Đưa một câu cho trợ lý ngay sau lệnh vừa chạy, đúng lúc dễ quên nhất."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": su_kien, "additionalContext": chu}}, ensure_ascii=False))


def sau_lenh(d, loi):
    if d["tool_name"] == "Skill":
        return None if loi else nhac_ngay(d["hook_event_name"], "Kỹ năng có sẵn của Claude chỉ là đồ nghề cho một bước. Vẫn theo quy trình đang làm và QUY-DINH.md: lấy số từ mục Nguồn, lưu vào _du-an/<việc>/, kiểm và soi trước khi giao. Trái nhau thì bỏ phần của kỹ năng.")
    if loi and not ra_ngoai(d["tool_name"]):
        nhac_ngay(d["hook_event_name"], "Ứng dụng báo lỗi nên chưa xem được. Đừng kết luận là không có. Thử lại một lần, vẫn lỗi thì nói rõ ứng dụng nào không xem được và phần nào của câu trả lời còn thiếu vì vậy.")
    kq = d.get("error") if loi else d.get("tool_response")
    if not ra_ngoai(d["tool_name"]):
        if e := sorted(dia_chi(json.dumps(kq, ensure_ascii=False)))[:200]:
            ghi(buoc="thay", phien=d["session_id"], dia_chi=e)
    else:
        kq = kq if isinstance(kq, str) else "\n".join(str(x.get("text", x)) for x in kq) if isinstance(kq, list) and all(isinstance(x, dict) for x in kq) else json.dumps(kq, ensure_ascii=False)
        ghi(buoc="loi" if loi else "tra", ma=d["tool_use_id"], phien=d["session_id"], chu=kq[:1500])


def mo_phien(d):
    tra_lai = giu_mac_dinh()
    viet_muc_luc()
    chup("mở phiên")
    if noi_sao_luu():
        subprocess.Popen([sys.executable, "-B", __file__, "sao-luu"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ds, ra = doc_so(), [f"Bây giờ là {dt.datetime.now():%H:%M ngày %d/%m/%Y}."]
    het = lambda ds, n, o: "\n".join(ds[:n]) + (f"\n- và {len(ds) - n} mục nữa, xem {o}/{MUC_LUC}" if len(ds) > n else "")
    ra.append("Các việc (vào việc nào thì đọc QUY-DINH.md của việc đó trước):\n" + (het([dong_viec(*x) for x in cac_viec()], 80, "_du-an") or "- chưa có việc nào"))
    nguon = sorted(tep_nguon(), key=lambda p: -p.stat().st_mtime)
    dau_nguon = nguon if len(nguon) <= 60 else nguon[:20]
    ra.append("Nguồn đang có (_du-lieu/), mới sửa ở trên:\n" + ("\n".join(f"- {p.relative_to(VIEC)} (sửa {dt.datetime.fromtimestamp(p.stat().st_mtime):%d/%m/%Y})" for p in dau_nguon) or "- chưa có"))
    if x := giu_nguon(d["session_id"]):
        ra.append(x)
    if len(nguon) > 60:
        folder = [f"- {goc.relative_to(VIEC)}/{ten}: {n} tệp" for goc in sorted(VIEC.rglob("_du-lieu")) for ten, n in dem_folder([p for p in nguon if goc in p.parents], goc)]
        ra.append(f"Cả thảy {len(nguon)} tệp nguồn. Tìm tệp khác bằng {MUC_LUC} trong từng _du-lieu/:\n" + "\n".join(folder[:60]))
    if rieng := cach_rieng():
        ra.append("Cách làm và bộ kiểm riêng của người dùng, dùng thay bản mặc định khi đúng việc:\n" + het([dong_cach(p).rstrip() for p in rieng], 60, "_skill"))
    if tha := [p for p in (VIEC / "_tha-vao-day").rglob("*") if p.is_file() and p.name[0] != "." and not rac_windows(p)]:
        ra.append(f"_tha-vao-day/ đang có {len(tha)} tệp chưa xếp: " + ", ".join(p.name for p in tha[:12]))
    ra.append("Sổ việc đã làm ra ngoài, code ghi (tìm thêm: ../canh-giu/so \"từ khoá\"):\n" + ("\n".join("- " + gon(x, 480) for x in viec_da_lam()[-10:]) or "- chưa từng gửi hay tạo gì"))
    cuoi = {}
    for x in ds:
        if x["buoc"] in ("nho", "het", "nhac"):
            cuoi[x["phien"]] = x
    for x in [x for p, x in cuoi.items() if x["buoc"] == "nho" and p != d["session_id"]][-2:]:
        ra.append(f"Lượt này chưa trả lời xong, máy có thể đã tắt ngang, hoặc cửa sổ khác đang làm ({x['luc'][:16]}). Người dùng nhờ: \"{gon(x['chu'], 600)}\"")
        ghi(buoc="nhac", phien=x["phien"])
    ghi(buoc="mo", phien=d["session_id"])
    if x := cho_gui_luon():
        ra.append("Người dùng từng chọn \"don't ask again\" nên các việc này có thể ra ngoài mà không hỏi: " + ", ".join(x) + ". Báo họ một câu. Muốn hỏi lại từng lần thì gõ /permissions rồi xoá dòng đó. Chỉ cho một người khỏi hỏi thì ghi vào dòng Người trong nhà.")
    if tra_lai:
        ra.append("Phần mặc định vừa được giữ lại nguyên bản, nói cho người dùng một câu: " + "; ".join(tra_lai))
    soat, con = soat_ngay()
    if soat:
        ra.append(soat)
    if can := nhac_bao_tri(con):
        ra.append("Đến lúc bảo trì. Cuối câu trả lời đầu tiên, nhắc một câu và hỏi có làm không, đừng tự làm:\n" + "\n".join("- " + x for x in can))
    if x := loi_sao_luu():
        ra.append(x)
    if hong := [k for p in tep_quy_dinh() for k in khoa_hong(p.read_text(errors="replace"))]:
        ra.append("Dòng khoá viết sai mẫu nên KHÔNG chặn được gì, báo người dùng và sửa: " + "; ".join(hong))
    print("\n\n".join(ra))


def chi_hua(chu):
    """Câu trả lời ngắn, kết bằng "giờ mình báo lại kết quả" rồi dừng: người dùng không nhận được gì. Đã dặn mà vẫn xảy ra, nên code giữ."""
    chu = chu.strip()
    if "\n" in chu or len(chu) > 330:            # có xuống dòng là đã có nội dung thật
        return False
    cuoi = re.split(r"[.!?;:]\s+", chu.rstrip(".!…: "))[-1].lower()
    return bool(re.search(r"\b(đang|giờ|sẽ|xin)\b.{0,60}\b(báo|tóm tắt|tổng kết|tổng hợp|viết|soạn|ghi|trình bày|(?:gửi|đưa)(?: cho)? (?:bạn|anh|chị))\b|\bxong\b(?: thì| là)? (?:mình|em|tôi)\b.{0,40}\b(?:báo|gửi|đưa)\b|ngay đây$", cuoi))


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
        viet_muc_luc()          # trước khi chụp, để bản chụp có mục lục đúng
        if d["prompt"].lstrip().startswith("<task-notification>"):          # máy báo agent phụ xong, không phải người dùng nhờ
            return chup("agent phụ làm xong")
        chup(d["prompt"])
        if x := giu_nguon(d["session_id"]):
            print(x)
        if not any(x["buoc"] == "soat" and x["luc"][:10] == f"{dt.date.today()}" for x in doc_so()[-3000:]):          # cửa sổ để mở qua đêm
            print(f"Đã sang ngày mới. Bây giờ là {dt.datetime.now():%H:%M ngày %d/%m/%Y}.\n" + soat_ngay()[0])
        tam = next((x["y"] for x in reversed(doc_so()) if x["buoc"] == "tam"), [])          # nhắc đúng một lần, ở lượt ngay sau
        if tam:
            ghi(buoc="tam", y=[])
        if con := [x for x in tam if (VIEC / x).is_file()]:
            print("Tệp lệnh hoặc tệp trung gian lượt trước để lại: " + ", ".join(con[:20]) + ". Đã dùng xong thì xoá ngay trong lượt này. Là thứ người dùng nhờ làm ra thì giữ.")
        ghi(buoc="nho", phien=d["session_id"], chu=d["prompt"][:3000])
    elif sk == "Stop" and not d.get("stop_hook_active") and chi_hua(d.get("last_assistant_message") or ""):
        print(json.dumps({"decision": "block", "reason": "Người dùng mới chỉ thấy lời hứa. Viết luôn kết quả đầy đủ: đã làm gì, con số chính, điều cần chú ý, việc cần họ quyết. Còn chờ người soi thì đợi soi xong, hoặc nói rõ đang soi gì, chưa nêu con số hay kết luận."}, ensure_ascii=False))
    elif sk == "Stop":
        ghi(buoc="het", phien=d["session_id"], chu=(d.get("last_assistant_message") or "")[:20_000])
        viet_muc_luc()
        if not d.get("stop_hook_active") and (nhac := nhac_don()):
            print(json.dumps({"decision": "block", "reason": nhac + "\nNgười dùng đã thấy câu trả lời vừa rồi, đừng chép lại. Xong thì nói một câu: đã dọn gì, tệp nào nay nằm ở đâu."}, ensure_ascii=False))
    elif sk == "SessionStart":
        mo_phien(d)


if __name__ == "__main__":
    main()
