"""Gọi một AI nhỏ, độc lập: không nạp luật, hook, công cụ nào, chỉ đọc chữ được đưa và trả về JSON."""
import json, os, re, shutil, subprocess, tempfile, unicodedata
from pathlib import Path


def goi_ai(vai, de, model="haiku", giay=25):
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    with tempfile.TemporaryDirectory() as tam:
        r = subprocess.run([claude, "-p", de, "--model", model, "--system-prompt", vai, "--setting-sources", "", "--disable-slash-commands", "--strict-mcp-config", "--tools", "",
                            "--no-session-persistence"], cwd=tam, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=giay, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})
    return json.loads(re.search(r"\{.*\}", r.stdout, re.S)[0])


def phang(s):
    return " ".join(re.sub(r"<[^>]+>|[*_`\"“”>|]", " ", unicodedata.normalize("NFC", s)).lower().split())


def trich_that(t, nguon):
    """Câu AI trích có thật trong nguồn không. Trích rút gọn bằng dấu ba chấm thì từng khúc phải có thật."""
    khuc = [k for x in re.split(r"\.\.\.|…|\n", t) if len(k := phang(x).strip(" .,;:")) > 1]
    return bool(khuc) and all(k in phang(nguon) for k in khuc)
