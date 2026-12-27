"""UserPromptSubmit. Tiếp tân: một model nhẹ đọc yêu cầu, chọn skill cần mở và luật cần nạp, không rõ thì bảo hỏi người dùng.
Chưa có skill hay luật theo việc nào thì không chạy. Hỏng hoặc quá giờ thì thôi, Claude tự chọn skill như bình thường."""
import json, os, re, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

VAI = "Bạn là người phân việc. Không làm việc, chỉ chọn skill và luật, rồi trả về đúng một dòng JSON."
DE = """SKILL
{skill}

LUẬT
{luat}

Hiểu việc thật sự cần làm, dù người dùng nói gián tiếp. Trả về đúng một dòng JSON: {{"skill": ["tên"], "luat": [số], "hoi": ""}}
- skill: chỉ cái thật sự cần cho yêu cầu MỚI NHẤT, thường là một. Chuyện riêng, hỏi vu vơ, hoặc không có cái nào thật hợp thì để rỗng, đừng gượng.
- Yêu cầu nối tiếp việc trước (sửa, đổi số, "làm tiếp") thì chọn lại skill và luật của việc trước. Đã chuyển sang việc khác thì chọn theo việc mới.
- luat: các luật mà việc này có thể đụng tới.
- hoi: chỉ khi yêu cầu có thể là hai việc khác hẳn nhau và đoạn chat trước không cho biết là việc nào. Ghi một câu hỏi ngắn kèm lựa chọn. Còn lại để chuỗi rỗng.

ĐOẠN CHAT TRƯỚC (chỉ để hiểu ngữ cảnh)
{truoc}

YÊU CẦU MỚI NHẤT
{loi}"""


def cac_skill():
    kq = {}
    for p in sorted(SKILL.glob("*/SKILL.md")):
        m = re.search(r"(?m)^description:\s*(.+)$", p.read_text(errors="replace")[:3000])
        kq[p.parent.name] = m[1].strip()[:300] if m else ""
    return kq


def hoi_model(de):
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    with tempfile.TemporaryDirectory() as tam:          # không nạp cấu hình, luật hay hook nào
        r = subprocess.run([claude, "-p", de, "--model", "haiku", "--system-prompt", VAI, "--setting-sources", "", "--disable-slash-commands",
                            "--strict-mcp-config", "--tools", "", "--no-session-persistence"], cwd=tam, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=15, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})
    m = re.search(r"\{.*\}", r.stdout, re.S)
    return json.loads(m[0]) if m else {}


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid, skill = d["session_id"], cac_skill()
    luat = [x.strip()[2:] for x in (AGENT / "luat" / "theo-viec.md").read_text().splitlines() if x.strip().startswith("- ")] \
        if (AGENT / "luat" / "theo-viec.md").exists() else []
    chon, loi, dau = {}, None, time.time()
    if (skill or luat) and (tra_bang("tiep-tan", []) or ("",))[0] != "CAM":
        ph = doc_phien(sid)
        truoc = [f"Người dùng: {l[:500]}" for _, l in ph["de_bai"][-3:] if l != d["prompt"]] + ([f"Trợ lý: {ph['tra_loi']}"] if ph.get("tra_loi") else [])
        try:
            chon = hoi_model(DE.format(skill="\n".join(f"{k}: {v}" for k, v in skill.items()) or "(chưa có)",
                                       luat="\n".join(f"{i}. {x}" for i, x in enumerate(luat, 1)) or "(chưa có)",
                                       truoc="\n".join(truoc) or "(không có)", loi=d["prompt"][:4000]))
        except (subprocess.TimeoutExpired, OSError, ValueError) as e:
            loi = type(e).__name__
    lay = lambda k: chon.get(k) if isinstance(chon.get(k), list) else [chon[k]] if chon.get(k) else []
    hoi = str(chon.get("hoi") or "").strip()[:400]
    can = [] if hoi else [s for s in dict.fromkeys(map(str, lay("skill"))) if s in skill][:3]
    ap = [luat[int(i) - 1] for i in dict.fromkeys(map(str, lay("luat"))) if i.isdigit() and 0 < int(i) <= len(luat)]
    with khoa():
        ph = doc_phien(sid)
        ph["can"] = can
        ghi_json(tep_phien(sid), ph)
    if not (skill or luat):
        return
    ghi_nhat_ky({**d, "tool_name": "tiep-tan", "tool_input": d["prompt"][:300]}, "loi" if loi else "chon",
                ket_qua=json.dumps({"skill": can, "luat": len(ap), "hoi": hoi, "giay": round(time.time() - dau, 1)}, ensure_ascii=False), ly_do=loi)
    ra = []
    if chua := [s for s in can if s not in ph["skill"]]:
        ra.append("Việc này cần skill: " + ", ".join(chua) + ". Mở bằng công cụ Skill trước khi làm.")
    if ap:
        ra.append("Luật của người dùng cho việc này:\n" + "\n".join(f"- {x}" for x in ap))
    if hoi:
        ra.append("Yêu cầu có thể là nhiều việc khác nhau. Đừng đoán, hỏi người dùng một câu kèm lựa chọn: " + hoi)
    if ra:
        print("\n\n".join(ra))


main()
