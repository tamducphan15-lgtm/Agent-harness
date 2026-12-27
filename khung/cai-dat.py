"""Tạo hoặc cập nhật trợ lý ở ~/tro-ly rồi gắn vào Claude Code. Chạy lại bao nhiêu lần cũng được, không đụng dữ liệu."""
import hashlib, json, os, re, shlex, shutil, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode = True

KHUNG = Path(__file__).resolve().parent
DICH = Path(os.environ.get("TRO_LY") or Path.home() / "tro-ly").resolve()
# Phần của khung: luôn thay bằng bản mới. Mọi tệp khác là mẫu: chỉ thay khi người dùng chưa sửa.
CUA_KHUNG = ["canh-giu/hooks", "canh-giu/lenh", "canh-giu/nguoi-soat.md", "canh-giu/file-quyen.json", "canh-giu/bo-thu/kiem-harness.py",
             "canh-giu/bo-thu/_mau", "Agent/viec/_mau", "Agent/cong-cu/mo-ho-so", "Agent/cong-cu/tra-cuu", "Agent/cong-cu/tinh"]
bam = lambda s: hashlib.sha256(s.encode()).hexdigest()

if str(DICH).startswith("/mnt/") or KHUNG in (DICH, *DICH.parents):
    sys.exit(f"Không đặt trợ lý ở {DICH} được.")
moi = not (DICH / "Agent").exists()
tep_moc = DICH / "canh-giu" / ".ban-mau.json"
moc = json.loads(tep_moc.read_text()) if tep_moc.exists() else {"ten": None, "mau": {}}
if not moc["ten"]:
    moc["ten"] = os.environ.get("TEN") or input("Tên bạn là gì (trợ lý sẽ gọi bạn như vậy)? ").strip() or "tôi"

for x in CUA_KHUNG:
    a, b = KHUNG / x, DICH / x
    b.parent.mkdir(parents=True, exist_ok=True)
    if a.is_dir():
        shutil.rmtree(b, ignore_errors=True)
        shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copyfile(a, b)
giu = []
for goc in ("Agent", "canh-giu"):
    for a in sorted((KHUNG / goc).rglob("*")):
        x = a.relative_to(KHUNG).as_posix()
        if not a.is_file() or "__pycache__" in x or any(x == k or x.startswith(k + "/") for k in CUA_KHUNG):
            continue
        s, b = a.read_text().replace("{TEN}", moc["ten"]), DICH / x
        if b.exists() and bam(b.read_text()) not in (moc["mau"].get(x), bam(s)):
            if moc["mau"].get(x) != bam(s):
                giu.append(x)
        else:
            b.parent.mkdir(parents=True, exist_ok=True)
            b.write_text(s)
        moc["mau"][x] = bam(s)
for x in ("ho-so", "cho-duyet", "tri-thuc/the", "tri-thuc/nguon", ".claude"):
    (DICH / "Agent" / x).mkdir(parents=True, exist_ok=True)
for p in [*(DICH / "canh-giu/lenh").iterdir(), *(DICH / "Agent/cong-cu").iterdir()]:
    p.chmod(0o755)
tep_moc.write_text(json.dumps(moc, ensure_ascii=False, indent=1))
(DICH / ".gitignore").write_text("agent-logs/\nthu-vien/\nAgent/.claude/\n__pycache__/\ncanh-giu/bo-thu/ket-qua/\n")

sys.path.insert(0, str(DICH / "canh-giu" / "hooks"))
from chung import AGENT, CANH, bay_gio, cau_hinh_hook, file_quyen, git, tao_muc_luc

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

# Thư viện để trợ lý tự tạo Word, Excel, PDF, biểu đồ. Thiếu thì mọi thứ khác vẫn chạy.
py = DICH / "thu-vien" / "bin" / "python"
if subprocess.run([str(py), "-c", "import docx, openpyxl, reportlab, matplotlib"], capture_output=True).returncode if py.exists() else True:
    print("Tải thư viện Word, Excel, PDF, biểu đồ...")
    for lenh in ([sys.executable, "-m", "venv", "--clear", str(DICH / "thu-vien")], [str(py), "-m", "pip", "install", "-q", "python-docx", "openpyxl", "reportlab", "matplotlib"]):
        if (r := subprocess.run(lenh, capture_output=True, text=True)).returncode:
            print("Chưa tải được thư viện Word, Excel, trợ lý chưa tự tạo được các loại tệp này. Chạy lại bộ cài khi có mạng.\n" + (r.stderr or r.stdout)[-300:])
            break

# Điểm khôi phục: git chỉ nằm trên máy này, không nối đi đâu
tao_muc_luc()
if not (DICH / ".git").exists():
    git("init", "-q")
    git("config", "user.name", moc["ten"])
    git("config", "user.email", "tro-ly@localhost")
git("add", "-A")
if git("diff", "--cached", "--quiet").returncode and (r := git("commit", "-qm", "Tạo trợ lý" if moi else "Cập nhật khung")).returncode:
    print("Không lưu được điểm khôi phục:", r.stderr or r.stdout)

# Biểu tượng ngoài màn hình. Windows do cai-dat-windows.ps1 tạo.
if sys.platform == "darwin" and (Path.home() / "Desktop").is_dir():
    p = Path.home() / "Desktop" / "Tro ly.command"
    p.write_text(f"#!/bin/bash\nexec {shlex.quote(str(CANH / 'lenh' / 'menu'))}\n")
    p.chmod(0o755)

print("Đang thử lớp canh...")
if subprocess.run([sys.executable, "-B", str(CANH / "bo-thu" / "kiem-harness.py")]).returncode:
    sys.exit("LỚP CANH CHƯA ĐẠT. Đừng dùng vội, chụp màn hình này gửi người hỗ trợ.")
print(f"\nXONG. {'Đã tạo' if moi else 'Đã cập nhật'} trợ lý ở {DICH}. Dữ liệu chỉ nằm trên máy này.")
if giu:
    print("Các tệp bạn đã sửa được giữ nguyên, dù khung có mẫu mới: " + ", ".join(giu))
