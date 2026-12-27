"""Tạo hoặc cập nhật trợ lý ở ~/tro-ly-ai rồi gắn vào Claude Code. Chạy lại bao nhiêu lần cũng được, không đụng dữ liệu."""
import hashlib, json, os, re, shlex, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path
sys.dont_write_bytecode = True

KHUNG = Path(__file__).resolve().parent
DICH = Path(os.environ.get("TRO_LY") or Path.home() / "tro-ly-ai").resolve()
# Phần của khung: luôn thay bằng bản mới
CUA_KHUNG = ["canh-giu/hooks", "canh-giu/lenh", "canh-giu/nguoi-soat.md", "canh-giu/file-quyen.json", "canh-giu/bang-phep",
             "canh-giu/bo-thu/kiem-harness.py", "canh-giu/bo-thu/_mau", "canh-giu/bo-thu/chung",
             "canh-giu/mau-skill.md", "cong-viec/CLAUDE.md", "cong-viec/_cong-cu/mo-du-an", "cong-viec/_cong-cu/tra-cuu", "cong-viec/_cong-cu/tinh"]
# Phần của người dùng: chỉ tạo khi chưa có, không bao giờ ghi đè
CUA_BAN = ["cong-viec/LUAT.md", "canh-giu/bang-phep-cua-toi", "canh-giu/luat-khoa"]

if str(DICH).startswith("/mnt/") or KHUNG in (DICH, *DICH.parents):
    sys.exit(f"Không đặt trợ lý ở {DICH} được.")
if DICH.is_dir() and any(DICH.iterdir()) and not (DICH / "canh-giu").is_dir():
    sys.exit(f"Đã có folder {DICH} nhưng không phải của trợ lý. Đổi tên folder đó rồi cài lại, để không lẫn đồ của bạn.")


def doi_ten_folder():
    """Bản cũ đặt ở ~/tro-ly, đồ của bạn ở Agent/. Nay là ~/tro-ly-ai và cong-viec/. Cuộc trò chuyện cũ của Claude Code đi theo."""
    cu = Path.home() / "tro-ly"
    truoc = cu if not os.environ.get("TRO_LY") and (cu / "canh-giu").is_dir() and not cu.is_symlink() and not DICH.exists() else DICH
    if not (truoc / "Agent" / "CLAUDE.md").is_file() or (truoc / "cong-viec").exists():
        return
    (truoc / "Agent").rename(truoc / "cong-viec")
    if truoc != DICH:
        truoc.rename(DICH)
    ma = lambda p: re.sub(r"[^A-Za-z0-9]", "-", str(p))         # cách Claude Code đặt tên folder lưu trò chuyện
    lich_su = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    if (lich_su / ma(truoc / "Agent")).is_dir() and not (lich_su / ma(DICH / "cong-viec")).exists():
        (lich_su / ma(truoc / "Agent")).rename(lich_su / ma(DICH / "cong-viec"))
    print(f"Đã đổi tên: trợ lý nay ở {DICH}, đồ của bạn ở {DICH / 'cong-viec'}.")


doi_ten_folder()
moi = not (DICH / "cong-viec").exists()
kieu_cu = (DICH / "cong-viec" / "cong-cu").is_dir()       # bản trước khi các hộc có dấu _
tep_moc = DICH / "canh-giu" / ".ban-mau.json"
moc = json.loads(tep_moc.read_text()) if tep_moc.exists() else {"ten": None}
if not moc["ten"]:
    moc["ten"] = os.environ.get("TEN") or input("Tên bạn là gì (trợ lý sẽ gọi bạn như vậy)? ").strip() or "tôi"


def chuyen_ban_cu():
    """Từ bản có tri-thuc/ và viec/ sang skill, luật, dữ liệu. Phần bạn tự thêm được tách ra tệp của bạn, bản cũ được cất lại."""
    ag, cu = DICH / "Agent", {d.strip() for d in (KHUNG / "mau-cu.txt").read_text().replace("{TEN}", moc["ten"]).splitlines()}
    cat = DICH / "canh-giu" / "ban-cu" / f"{datetime.now():%Y%m%d-%H%M%S}"
    for x in ("cong-viec/CLAUDE.md", "canh-giu/bang-phep", "cong-viec/viec"):
        if (DICH / x).is_dir():
            shutil.copytree(DICH / x, cat / x)
        elif (DICH / x).exists():
            (cat / x).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(DICH / x, cat / x)
    bao, phep = [], []
    if (ag / "tri-thuc").is_dir():
        (ag / "du-lieu").mkdir(exist_ok=True)
        for p in (ag / "tri-thuc").iterdir():
            if p.name != "muc-luc.md" and not (ag / "du-lieu" / p.name).exists():
                shutil.move(str(p), str(ag / "du-lieu" / p.name))
        shutil.move(str(ag / "tri-thuc"), str(cat / "tri-thuc-con-lai"))
        bao.append("tri-thuc -> du-lieu")
    if (ag / "cho-duyet" / "tri-thuc").is_dir() and not (ag / "cho-duyet" / "du-lieu").exists():
        (ag / "cho-duyet" / "tri-thuc").rename(ag / "cho-duyet" / "du-lieu")
    them = []
    for t in (ag / "CLAUDE.md", ag / "viec" / "chung" / "CLAUDE.md"):
        them += [d.rstrip() for d in (t.read_text().splitlines() if t.exists() else [])
                 if d.strip() and d.strip() not in cu and not d.startswith("#") and not re.match(r"- Loại việc:|`chung` là mặc định", d.strip())]
    for v in sorted((ag / "viec").glob("*/CLAUDE.md")) if (ag / "viec").is_dir() else ():
        ten, dich = v.parent.name, ag / "skill" / v.parent.name
        if ten in ("chung", "_mau") or dich.exists():
            continue
        chu = v.read_text()
        m = re.search(r"(?m)^Mục tiêu:\s*(.+)$", chu)
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(v.parent, dich)
        (dich / "CLAUDE.md").unlink()
        (dich / "SKILL.md").write_text(f"---\nname: {ten}\ndescription: Dùng cho việc {ten.replace('-', ' ')}. {m[1].strip() if m else ''}\n---\n{chu}")
        phep.append(f"chay-code | CAM | {ten} | -")        # loại việc cũ vốn không được chạy code
        bao.append(f"viec/{ten} -> skill/{ten}")
    if (ag / "viec").is_dir():
        shutil.rmtree(ag / "viec")          # đã có bản cất ở ban-cu
    tep = DICH / "canh-giu" / "bang-phep"
    goc = tep.read_text() if tep.exists() else ""
    gon = lambda d: " | ".join(c.strip() for c in d.split("#")[0].split("|"))
    co = {gon(d) for d in cu if "|" in d}
    for d in map(gon, goc.splitlines()):
        if d.count("|") == 3 and d not in co:
            o = d.split(" | ")
            if o[0] == "chay-code" and o[2] != "chung":
                phep = [p for p in phep if p != f"chay-code | CAM | {o[2]} | -"]
            phep.append(" | ".join([o[0], o[1], o[2].replace("chung", "tất cả"), o[3]]))
    if "chay-code:" in goc and not re.search(r"(?m)^chay-code", goc):
        phep.append("chay-code | CAM | tất cả | -")         # bạn đã tự tắt
    return bao, them, list(dict.fromkeys(phep)), cat


cu = chuyen_ban_cu() if any((DICH / "cong-viec" / x).is_dir() for x in ("tri-thuc", "viec")) else None
bam = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for x in ("cong-viec/CLAUDE.md", "canh-giu/bang-phep"):      # tệp của khung mà bạn lỡ sửa thẳng vào: cất lại trước khi thay
    if not cu and (DICH / x).exists() and moc.get(x) not in (None, bam(DICH / x)):
        cat = DICH / "canh-giu" / "ban-cu" / f"{datetime.now():%Y%m%d-%H%M%S}" / x
        cat.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DICH / x, cat)
        print(f"Bạn đã sửa {x}, tệp này thuộc về khung nên được thay mới. Bản của bạn cất ở {cat}. "
              f"Phần muốn giữ hãy chép sang {'cong-viec/LUAT.md' if 'CLAUDE' in x else 'canh-giu/bang-phep-cua-toi'}.")
for x in CUA_KHUNG:
    a, b = KHUNG / x, DICH / x
    b.parent.mkdir(parents=True, exist_ok=True)
    if a.is_dir():
        shutil.rmtree(b, ignore_errors=True)
        shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__"))
    elif x == "cong-viec/CLAUDE.md":
        b.write_text(a.read_text().replace("{TEN}", moc["ten"]))
    else:
        shutil.copyfile(a, b)
for x in CUA_BAN:
    if not (DICH / x).exists():
        (DICH / x).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(KHUNG / x, DICH / x)
if cu:
    bao, them, phep, cat = cu
    if them:
        with open(DICH / "cong-viec/LUAT.md", "a") as f:
            f.write("\n".join(["", *them]) + "\n")
    if phep:
        with open(DICH / "canh-giu/bang-phep-cua-toi", "a") as f:
            f.write("\n".join(phep) + "\n")
    print("Đã chuyển sang cách sắp mới: " + ", ".join(bao) + (f"; {len(them)} dòng luật bạn tự thêm sang LUAT.md" if them else "") +
          (f"; {len(phep)} dòng quyền sang bang-phep-cua-toi" if phep else "") + f". Bản cũ cất ở {cat}")
# Sổ bài học của bản cũ: chuyển các dòng còn hạn sang luật
so = DICH / "cong-viec" / "bai-hoc.md"
if so.exists():
    nay, luat = f"{datetime.now():%Y-%m-%d}", []
    for d in so.read_text().splitlines():
        if m := re.match(r"\[([^\]]*)\]\s*(.+)", d):
            han = re.search(r"hạn (\d{4}-\d\d-\d\d)", m[1])
            if not han or han[1] >= nay:
                luat.append(f"- {m[2]}" + (f" (tới hết {han[1]})" if han else ""))
    if luat:
        with open(DICH / "cong-viec/LUAT.md", "a") as f:
            f.write("\n".join(["", *luat]) + "\n")
    cat = DICH / "canh-giu" / "ban-cu" / f"{datetime.now():%Y%m%d-%H%M%S}"
    cat.mkdir(parents=True, exist_ok=True)
    shutil.move(str(so), str(cat / "bai-hoc.md"))
    print(f"Đã chuyển {len(luat)} bài học sang LUAT.md. Bản cũ cất ở {cat}")
nhap = DICH / "cong-viec" / "cho-duyet" / "bai-hoc.md"       # bài học đang chờ duyệt
if nhap.exists():
    with open(nhap.parent / "LUAT.md", "a") as f:
        f.writelines(f"- {m[1]}\n" for d in nhap.read_text().splitlines() if (m := re.match(r"\[[^\]]*\]\s*(.+)", d)))
    nhap.unlink()
# Folder luat/ của bản cũ: gộp vào LUAT.md ở gốc cây
for goc in (DICH / "cong-viec", DICH / "cong-viec" / "cho-duyet"):
    dong = [d.strip() for x in ("cua-toi.md", "theo-viec.md") if (goc / "luat" / x).exists() for d in (goc / "luat" / x).read_text().splitlines() if d.startswith("- ")]
    if (goc / "luat").is_dir():
        if dong:
            with open(goc / "LUAT.md", "a") as f:
                f.write("\n".join(["", *dong]) + "\n")
        cat = DICH / "canh-giu" / "ban-cu" / f"{datetime.now():%Y%m%d-%H%M%S}"
        cat.mkdir(parents=True, exist_ok=True)
        shutil.move(str(goc / "luat"), str(cat / f"luat-{goc.name}"))
        print(f"Đã gộp {len(dong)} luật vào {'LUAT.md' if goc.name == 'cong-viec' else 'cho-duyet/LUAT.md'}. Muốn xếp chúng vào từng ngăn việc thì nhờ trợ lý: \"Xếp lại luật và skill thành cây việc giúp mình\".")
(DICH / "cong-viec" / "skill" / "_mau.md").unlink(missing_ok=True)


HOC = {"ho-so": "_du-an", "du-lieu": "_du-lieu", "skill": "_skill", "cong-cu": "_cong-cu", "cho-duyet": "_cho-duyet", "tha-vao-day": "_tha-vao-day"}


def them_gach(n):
    """Bản cũ: các hộc chưa có dấu _, và _du-an/ tên là ho-so/. Mã cũ như HS-0001 giữ nguyên, vẫn mở được."""
    for p in sorted(p for p in n.iterdir() if p.is_dir() and not p.is_symlink() and p.name[0] not in "._"):
        if p.name not in HOC:
            them_gach(p)
            continue
        b = n / HOC[p.name]
        if not b.exists():
            p.rename(b)
            continue
        for t in sorted(t for t in p.rglob("*") if t.is_file() or t.is_symlink()):
            dich = b / t.relative_to(p)
            if os.path.lexists(dich):       # trùng tên: giữ bản mới, cất bản cũ
                dich = DICH / "canh-giu" / "ban-cu" / f"{datetime.now():%Y%m%d-%H%M%S}" / t.relative_to(DICH)
            dich.parent.mkdir(parents=True, exist_ok=True)
            t.rename(dich)
        shutil.rmtree(p)


if kieu_cu:
    ag = DICH / "cong-viec"
    for x in ("mo-ho-so", "tra-cuu", "tinh"):               # của khung, đã có bản mới
        (ag / "cong-cu" / x).unlink(missing_ok=True)
    (ag / "ho-so" / "so-ho-so.csv").unlink(missing_ok=True)      # sổ này code tự viết lại
    them_gach(ag)
    if (ag / "_cho-duyet").is_dir():
        them_gach(ag / "_cho-duyet")
        (ag / "_cho-duyet" / "chuyen-thu-thu").unlink(missing_ok=True)       # thủ thư tự rà lại
        if (p := ag / "_cho-duyet" / "chuyen").is_file():
            p.write_text(re.sub(r"(?<![\w-])(ho-so|du-lieu|skill|tha-vao-day)(?=/|\s*\||\s*$)", lambda m: HOC[m[1]], p.read_text(), flags=re.M))
    print("Các folder chứa đồ nay có dấu _ ở đầu (_du-lieu, _skill, _du-an...), folder không có dấu _ là một việc. ho-so đổi tên thành _du-an.")
    so = DICH / "agent-logs"
    if (so / "ho-so").is_dir() and not (so / "du-an").exists():     # sổ đã gửi, bộ đếm
        (so / "ho-so").rename(so / "du-an")
    for p in (so / "phien").glob("*.json"):
        x = json.loads(p.read_text())
        if "ho_so" in x:
            x["du_an"] = x.pop("ho_so")
            p.write_text(json.dumps(x, ensure_ascii=False, indent=1))
for x in ("_du-an", "_cho-duyet", "_du-lieu", "_tha-vao-day", ".claude"):
    (DICH / "cong-viec" / x).mkdir(parents=True, exist_ok=True)
for p in [*(DICH / "canh-giu/lenh").iterdir(), *(DICH / "cong-viec/_cong-cu").iterdir()]:
    p.chmod(0o755)
tep_moc.write_text(json.dumps({"ten": moc["ten"], **{x: bam(DICH / x) for x in ("cong-viec/CLAUDE.md", "canh-giu/bang-phep")}}, ensure_ascii=False))
(DICH / ".gitignore").write_text("agent-logs/\nthu-vien/\nAgent/.claude/\n__pycache__/\ncanh-giu/bo-thu/ket-qua/\n")

sys.path.insert(0, str(DICH / "canh-giu" / "hooks"))
from chung import AGENT, CANH, THA, bay_gio, cau_hinh_hook, file_quyen, git, noi_skill, tao_muc_luc

# Gắn vào Claude Code. Giữ nguyên mọi hook khác, chỉ thay phần của mình.
nha = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
nha.mkdir(exist_ok=True)
tep = nha / "settings.json"
cu = json.loads(tep.read_text()) if tep.exists() and tep.read_text().strip() else {}
truoc = json.dumps(cu, sort_keys=True)
if cu.pop("disableAllHooks", None):
    print("Lưu ý: Claude Code đang tắt mọi hook, đã bật lại vì lớp canh cần hook.")
hooks = cu.setdefault("hooks", {})
cua_minh = lambda h: any("/canh-giu/hooks/" in str(x) for y in h.get("hooks", []) for x in y.get("args", []))
for sk in list(hooks):
    hooks[sk] = [h for h in hooks[sk] if not cua_minh(h)]
for sk, h in cau_hinh_hook(DICH).items():
    hooks.setdefault(sk, []).extend(h)
cu["hooks"] = {k: v for k, v in hooks.items() if v}
if json.dumps(cu, sort_keys=True) != truoc:
    if tep.exists():
        shutil.copy2(tep, nha / f"settings.json.truoc-tro-ly-{bay_gio():%Y%m%d%H%M%S}")
    tep.write_text(json.dumps(cu, ensure_ascii=False, indent=2) + "\n")
(nha / "agents").mkdir(exist_ok=True)
shutil.copyfile(CANH / "nguoi-soat.md", nha / "agents" / "nguoi-soat.md")
tep, quyen = AGENT / ".claude" / "settings.local.json", json.loads(file_quyen(DICH))
if tep.exists():        # giữ những công cụ bạn đã chọn "đừng hỏi lại"
    quyen["permissions"]["allow"] = json.loads(tep.read_text()).get("permissions", {}).get("allow", [])
tep.write_text(json.dumps(quyen, ensure_ascii=False, indent=2) + "\n")

# Thư viện để trợ lý tự tạo Word, Excel, PowerPoint, PDF, biểu đồ. Thiếu thì mọi thứ khác vẫn chạy.
py = DICH / "thu-vien" / "bin" / "python"
if subprocess.run([str(py), "-c", "import docx, openpyxl, reportlab, matplotlib, pypdf, pptx"], capture_output=True).returncode if py.exists() else True:
    print("Tải thư viện Word, Excel, PowerPoint, PDF, biểu đồ...")
    for lenh in ([sys.executable, "-m", "venv", "--clear", str(DICH / "thu-vien")], [str(py), "-m", "pip", "install", "-q", "python-docx", "openpyxl", "reportlab", "matplotlib", "pypdf", "python-pptx"]):
        if (r := subprocess.run(lenh, capture_output=True, text=True)).returncode:
            print("Chưa tải được thư viện Word, Excel, trợ lý chưa tự tạo được các loại tệp này. Chạy lại bộ cài khi có mạng.\n" + (r.stderr or r.stdout)[-300:])
            break

# Điểm khôi phục: git chỉ nằm trên máy này, không nối đi đâu
tao_muc_luc()
noi_skill()
if not (DICH / ".git").exists():
    git("init", "-q")
    git("config", "user.name", moc["ten"])
    git("config", "user.email", "tro-ly@localhost")
git("add", "-A")
if git("diff", "--cached", "--quiet").returncode and (r := git("commit", "-qm", "Tạo trợ lý" if moi else "Cập nhật khung")).returncode:
    print("Không lưu được điểm khôi phục:", r.stderr or r.stdout)

# Biểu tượng ngoài màn hình. Windows do cai-dat-windows.ps1 tạo.
man = Path.home() / "Desktop"
if (man / "Tha tai lieu vao day").is_symlink() and not (man / "Tha tai lieu vao day").exists():      # trỏ vào chỗ của bản cũ
    (man / "Tha tai lieu vao day").unlink()
if man.is_dir() and not (man / "Tha tai lieu vao day").exists() and not os.environ.get("TRONG_WINDOWS"):
    (man / "Tha tai lieu vao day").symlink_to(THA)
if sys.platform == "darwin" and (Path.home() / "Desktop").is_dir():
    p = Path.home() / "Desktop" / "Tro ly.command"
    p.write_text(f"#!/bin/bash\nexec {shlex.quote(str(CANH / 'lenh' / 'menu'))}\n")
    p.chmod(0o755)

from giu_cay import giu_cay, loi_bao
print("".join(f"Lưu ý: {x}\n" for x in loi_bao(*giu_cay())), end="")       # chụp cây, để biết khi có người lỡ tay
print("Đang thử lớp canh...")
if subprocess.run([sys.executable, "-B", str(CANH / "bo-thu" / "kiem-harness.py")]).returncode:
    sys.exit("LỚP CANH CHƯA ĐẠT. Đừng dùng vội, chụp màn hình này gửi người hỗ trợ.")
print(f"\nXONG. {'Đã tạo' if moi else 'Đã cập nhật'} trợ lý ở {DICH}. Dữ liệu chỉ nằm trên máy này.")
