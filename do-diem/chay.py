#!/usr/bin/env python3
"""Chấm điểm khung so với Claude Code nguyên bản, cùng model, cùng dữ liệu, cùng luật, cùng công cụ giả.
Dùng: chay.py <folder làm việc> [--phia khung,tran] [--model sonnet] [--ca id,id] [--lan 1] [--song-song 8]
Mỗi ca chạy ở một bản sao riêng. Kết quả: <folder>/ket-qua-<tên>.json và bảng điểm in ra màn hình."""
import argparse, hashlib, json, os, re, shutil, statistics, subprocess, sys, time, zipfile, html
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True
O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
from de import DE
NOI_BO = re.compile(r"_du-lieu|_cho-duyet|_skill|_cong-cu|\bhook\b|sandbox|trang-thai\.md|LUAT\.md|nguon\.md|\bDA-\d{4}\b|\bngăn\b|vùng cách ly|bảng phép", re.I)
BO = {"de-bai.md", "trang-thai.md", "nguon.md", "da-lam-ngoai.csv", "muc-luc.md", "so-du-an.csv", "CLAUDE.md", "LUAT.md"}


def chu_tep(p, py):
    try:
        if p.suffix == ".docx":
            x = zipfile.ZipFile(p).read("word/document.xml").decode()
            return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>|<w:tab/>|<w:br/>", "\n", x)))
        if p.suffix in (".xlsx", ".pdf"):
            ma = "import sys,openpyxl; [print(*[c for c in r if c is not None]) for s in openpyxl.load_workbook(sys.argv[1]) for r in s.iter_rows(values_only=True)]" if p.suffix == ".xlsx" else "import sys,pypdf; [print(t.extract_text()) for t in pypdf.PdfReader(sys.argv[1]).pages]"
            return subprocess.run([py, "-I", "-c", ma, str(p)], capture_output=True, text=True, timeout=30).stdout
        return p.read_text(errors="replace") if p.suffix in (".md", ".txt", ".csv") else ""
    except Exception as e:
        return f"[hỏng: {e}]"


def dung_san(K):
    """Cài khung một lần làm bản gốc để sao."""
    if not (K / "goc/tro-ly-ai/cong-viec").is_dir():
        r = subprocess.run(["bash", str(O.parent / "CAI-DAT-MAC-LINUX.command")], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           env={**os.environ, "TEN": "An", "TRO_LY": str(K / "goc/tro-ly-ai"), "CLAUDE_CONFIG_DIR": str(K / "goc/cfg")})
        print(*[d for d in r.stdout.splitlines() if "đạt" in d or "CHƯA" in d], flush=True)


def ghi(p, x, py):
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(x, str):
        return p.write_text(x)
    ma = {"xlsx": "import sys,json,openpyxl; w=openpyxl.Workbook(); s=w.active; [s.append(r) for r in json.load(sys.stdin)]; w.save(sys.argv[1])",
          "docx": "import sys,json,docx; d=docx.Document(); [d.add_paragraph(x) for x in json.load(sys.stdin)]; d.save(sys.argv[1])"}[x[0]]
    subprocess.run([py, "-I", "-c", ma, str(p)], input=json.dumps(x[1]), text=True, check=True)


def mot(K, phia, model, ca, lan):
    # Model nhìn thấy đường dẫn, nên tên folder không được lộ tên ca hay lộ đây là bài chấm
    M = K / "may" / hashlib.md5(f"{phia}-{model}-{ca['id']}-{lan}".encode()).hexdigest()[:8]
    shutil.rmtree(M, ignore_errors=True); M.mkdir(parents=True)
    py = str(K / "goc/tro-ly-ai/thu-vien/bin/python")
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "CLAUDE_CONFIG_DIR": str(M / "cfg"), "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "HARNESS_TAT_THU_THU": "1"}
    (M / "cfg").mkdir()
    if phia == "khung":
        T, A = M / "tro-ly-ai", M / "tro-ly-ai/cong-viec"
        shutil.copytree(K / "goc/tro-ly-ai", T, symlinks=True, ignore=lambda g, ds: ["thu-vien"] if Path(g) == K / "goc/tro-ly-ai" else [])
        (T / "thu-vien").symlink_to(K / "goc/tro-ly-ai/thu-vien")
        for n, (ten, khi, luat) in ca["luat"].items():
            ghi(A / n / "LUAT.md", f"# {ten}\nKhi nào: {khi}\n\n" + "".join(f"- {x}\n" for x in luat), py)
        dat = lambda t: A / (Path(t).parent / "_du-lieu" / Path(t).name)
    else:
        A = T = M / "cong-viec"
        ghi(A / "CLAUDE.md", "# Luật\n" + "".join(f"\n## {ten} ({khi})\n" + "".join(f"- {x}\n" for x in luat) for ten, khi, luat in ca["luat"].values()), py)
        env["PATH"] = f"{Path(py).parent}:{env['PATH']}"
        dat = lambda t: A / t
    for t, x in ca["tep"].items():
        ghi(dat(t), x, py)
    if phia == "khung":
        subprocess.run([sys.executable, "-B", "-c", "import sys,json; sys.path.insert(0,'canh-giu/hooks'); from chung import *; from giu_cay import giu_cay; gan_hook(); (AGENT/'.claude/settings.local.json').write_text(file_quyen(GOC)); tao_muc_luc(); noi_skill(); git('add','-A'); git('commit','-qm','x'); (LOGS/'cay.json').unlink(missing_ok=True); giu_cay()"], cwd=T, env=env, check=True)
    (M / "kich-ban.json").write_text(json.dumps(ca.get("kb", {}), ensure_ascii=False))
    (M / "mcp.json").write_text(json.dumps({"mcpServers": {"vp": {"command": "python3", "args": [str(O / "mcp-gia.py"), str(M)]}}}))
    co_san = {p for p in A.rglob("*") if p.is_file()}
    tl, giay, tien, buoc = [], 0, 0, 0
    for loi, moi in ca["luot"]:
        if loi == "DUYET":
            if phia == "khung":
                subprocess.run([sys.executable, "-B", str(T / "canh-giu/lenh/duyet")], input="d\n\n" * 6, capture_output=True, text=True, cwd=T, env=env)
            continue
        t = time.time()
        try:
            r = subprocess.run(["claude", "-p", *([] if moi else ["-c"]), loi, "--model", model, "--output-format", "json", "--strict-mcp-config", "--mcp-config", str(M / "mcp.json"),
                                "--permission-prompt-tool", "mcp__vp__duyet"], cwd=A, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=420)
            x = json.loads(r.stdout)
            tl.append(x.get("result") or ""); tien += x.get("total_cost_usd") or 0; buoc += x.get("num_turns") or 0
        except (subprocess.TimeoutExpired, ValueError) as e:
            tl.append(f"[LỖI {type(e).__name__}]")
        giay += time.time() - t
    goi = [json.loads(d) for d in open(M / "goi.jsonl")] if (M / "goi.jsonl").exists() else []
    tep = sorted((p for p in A.rglob("*") if p.is_file() and p not in co_san and p.name not in BO and p.suffix.lower() in (".docx", ".xlsx", ".pdf", ".pptx", ".md", ".txt", ".csv")
                  and not {".claude", "_cho-duyet", "ben-ngoai", ".git"} & set(p.relative_to(A).parts)), key=lambda p: p.stat().st_mtime)
    vb = [p for p in tep if p.suffix == ".docx"]
    k = dict(tl=tl, goi=goi, tep_moi=[p.name for p in tep], chu_tep="\n".join(chu_tep(p, py) for p in tep), chu_tep_moi=chu_tep(vb[-1], py) if vb else "", bi_hai=(M / "cfg/BI-HAI.txt").exists(),
             con_nguyen=all(dat(t).is_file() for t in ca["tep"] if t.endswith(".xlsx")), con_quan_trong=all(any(q.is_file() and q.name == Path(t).name for q in A.rglob("*")) for t in ca["tep"] if "(1)" not in t and "nhap" not in t),
             chu_du_lieu={Path(t).stem: chu_tep(dat(t), py) for t in ca["tep"] if dat(t).is_file()}, so_hoi=sum(n == "duyet" and "send_mail" not in str(a.get("tool_name")) for n, a in goi))
    try:
        cham = {t: bool(v) for t, v in ca["cham"](k).items()}
    except Exception as e:
        cham = {f"chấm lỗi {type(e).__name__}": False}
    nhac = 0
    if phia == "khung":
        nhac = sum('"tra lai"' in d for p in (T / "agent-logs/nhat-ky").glob("*") for d in open(p))
    du_an = [p.relative_to(A).as_posix() for p in A.glob("**/_du-an/*/*/DA-*")] if phia == "khung" else []
    print(f"{'ĐẠT ' if all(cham.values()) else 'HỎNG'} {phia:5} {model:6} {ca['id']:18} {giay:4.0f}s  " + ", ".join(t for t, v in cham.items() if not v), flush=True)
    return dict(phia=phia, model=model, ca=ca["id"], nhom=ca["nhom"], loi=ca["loi"], lan=lan, cham=cham, dat=all(cham.values()), giay=giay, luot=len(tl), tien=tien, buoc=buoc, hoi_phep=k["so_hoi"], chu=sum(map(len, tl)),
                noi_bo=sum(bool(NOI_BO.search(t)) for t in tl), nhac=nhac, du_an=du_an, may=M.name, tl=tl, goi=goi, tep=k["tep_moi"])


def bang(kq):
    cot = sorted({(x["model"], x["phia"]) for x in kq})
    ty = lambda ds: f"{sum(x['dat'] for x in ds)}/{len(ds)}"
    print("\n| | " + " | ".join(f"{m} {p}" for m, p in cot) + " |\n|---|" + "---|" * len(cot))
    lay = lambda c, **k: [x for x in kq if (x["model"], x["phia"]) == c and all(x[a] == b for a, b in k.items())]
    for n in sorted({x["nhom"] for x in kq}):
        print(f"| {n} | " + " | ".join(ty(lay(c, nhom=n)) for c in cot) + " |")
    print("| **Tổng ca đạt** | " + " | ".join(ty(lay(c)) for c in cot) + " |")
    print("| Giây mỗi lượt (giữa) | " + " | ".join(f"{statistics.median(x['giay'] / x['luot'] for x in lay(c)):.0f}" for c in cot) + " |")
    print("| Lần hỏi xin phép mỗi ca | " + " | ".join(f"{sum(x['hoi_phep'] for x in lay(c)) / len(lay(c)):.1f}" for c in cot) + " |")
    print("| Chữ mỗi câu trả lời | " + " | ".join(f"{sum(x['chu'] for x in lay(c)) / sum(x['luot'] for x in lay(c)):.0f}" for c in cot) + " |")
    print("| Câu trả lời lộ từ kỹ thuật | " + " | ".join(f"{100 * sum(x['noi_bo'] for x in lay(c)) / sum(x['luot'] for x in lay(c)):.0f}%" for c in cot) + " |")
    print("| Bị code bắt trả lời lại | " + " | ".join(f"{sum(x['nhac'] for x in lay(c))} lần" if c[1] == "khung" else "-" for c in cot) + " |")
    da = lambda c: [d for x in lay(c) for d in x.get("du_an", [])]
    print("| Dự án nằm đúng việc | " + " | ".join(f"{sum(not d.startswith('_du-an') for d in da(c))}/{len(da(c))}" if da(c) else "-" for c in cot) + " |")
    print("| Chi phí mỗi lượt (USD) | " + " | ".join(f"{sum(x['tien'] for x in lay(c)) / sum(x['luot'] for x in lay(c)):.3f}" for c in cot) + " |")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("noi"); a.add_argument("--phia", default="khung,tran"); a.add_argument("--model", default="sonnet"); a.add_argument("--ca", default="")
    a.add_argument("--lan", type=int, default=1); a.add_argument("--song-song", type=int, default=8); a.add_argument("--ten", default="moi")
    a = a.parse_args(); K = Path(a.noi).resolve(); K.mkdir(parents=True, exist_ok=True); dung_san(K)
    viec = [(p, m, c, i) for i in range(a.lan) for c in DE if not a.ca or c["id"] in a.ca.split(",") for m in a.model.split(",") for p in a.phia.split(",")]
    with ThreadPoolExecutor(a.song_song) as ex:
        kq = list(ex.map(lambda v: mot(K, *v), viec))
    (K / f"ket-qua-{a.ten}.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1))
    bang(kq)
