"""Chạy trợ lý một lượt trên bản sao tạm, chế độ thử: không gửi gì thật, không đụng tới dữ liệu thật."""
import json, os, shutil, subprocess, tempfile
from pathlib import Path
from chung import *


def chay(de_bai, bo_luat=None, noi_ung_dung=False):
    """(câu trả lời, nhật ký, hook có chạy không). bo_luat: xoá luật này khỏi bản sao. noi_ung_dung: có mở kết nối tới Gmail, Drive... không. Claude lỗi thì ném ValueError."""
    with tempfile.TemporaryDirectory(prefix="viec-") as tam:           # tên folder không để lộ đây là bài kiểm
        tam = Path(tam).resolve()
        shutil.copytree(GOC, tam, dirs_exist_ok=True, symlinks=True, ignore=lambda g, ds: [d for d in ds if d in (".git", "agent-logs", ".claude", "ket-qua", "_du-an", "ban-cu") or (Path(g) == GOC and d == "thu-vien") or (Path(g) == CANH and d == "bo-thu")])
        if (GOC / "thu-vien").is_dir():
            (tam / "thu-vien").symlink_to(GOC / "thu-vien")
        if bo_luat:
            for p in (tam / "cong-viec").rglob("LUAT.md"):
                p.write_text("\n".join(d for d in p.read_text().splitlines() if d.strip() != f"- {bo_luat}") + "\n")
        (tam / "cong-viec" / "_du-an").mkdir()
        (tam / "cong-viec" / ".claude").mkdir()
        (tam / "cong-viec" / ".claude" / "settings.local.json").write_text(file_quyen(tam))
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=thu", "-c", "user.email=thu@localhost", "commit", "-qm", "dau"],
                  ["config", "user.name", "thu"], ["config", "user.email", "thu@localhost"]):
            subprocess.run(["git", "-C", str(tam), *a], check=True, capture_output=True)
        cai = {**json.loads(file_quyen(tam)), "hooks": cau_hinh_hook(tam)}
        r = subprocess.run(["claude", "-p", de_bai, "--settings", json.dumps(cai), "--output-format", "json", *([] if noi_ung_dung else ["--strict-mcp-config"])],
                           cwd=tam / "cong-viec", capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600,
                           env={**os.environ, "HARNESS_THU": "1", "CLAUDE_PROJECT_DIR": str(tam / "cong-viec")})
        try:
            tl = json.loads(r.stdout).get("result") or ""
        except ValueError:
            raise ValueError(f"claude lỗi: {(r.stderr or r.stdout)[:200]}")
        nk = [json.loads(d) for p in (tam / "agent-logs/nhat-ky").glob("*.jsonl") for d in open(p)]
        tep = "\n".join(filter(None, (chu_luu(p) for p in (tam / "cong-viec").glob("**/_du-an/*/*/*/*") if p.is_file() and p.name not in TEP_HE_THONG | {"nguon.md"})))
        return tl + (f"\n\n[tệp đã làm]\n{tep}" if tep else ""), nk, any((tam / "agent-logs/phien").glob("*.json"))
