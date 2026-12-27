"""UserPromptSubmit. Tiếp tân: một model nhẹ chỉ chọn ngăn việc và skill. Code tự gom luật từ gốc xuống ngăn đó và đưa thẳng nội dung skill."""
import json, os, re, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

VAI = "Bạn là người phân việc. Không làm việc, chỉ chọn ngăn việc và skill, rồi trả về đúng một dòng JSON."
DE = """CÂY VIỆC (ngăn con nằm trong ngăn cha)
{cay}

Hiểu việc thật sự cần làm, dù người dùng nói gián tiếp. Trả về đúng một dòng JSON: {{"viec": ["đường/dẫn"], "skill": ["tên"], "hoi": ""}}
- viec: ngăn sâu nhất khớp với yêu cầu MỚI NHẤT, thường là một. Chép đúng đường dẫn có trong cây ở trên, không tự nghĩ ra ngăn con. Yêu cầu gồm hai việc, hoặc phân vân giữa hai ngăn cùng có thể đúng, thì chọn cả hai. Chuyện riêng, hỏi vu vơ, hoặc không ngăn nào thật hợp thì để rỗng.
- skill: skill thật sự cần, nằm trong ngăn đã chọn hoặc các ngăn cha của nó. Không cần thì để rỗng.
- Yêu cầu nối tiếp việc trước (sửa, đổi số, "làm tiếp") thì chọn lại ngăn của việc trước. Đã chuyển sang việc khác thì chọn theo việc mới.
- hoi: chỉ khi yêu cầu có thể là hai việc khác hẳn nhau và đoạn chat trước không cho biết là việc nào. Ghi một câu hỏi ngắn kèm lựa chọn. Còn lại để chuỗi rỗng.

ĐOẠN CHAT TRƯỚC (chỉ để hiểu ngữ cảnh)
{truoc}

YÊU CẦU MỚI NHẤT
{loi}"""


def ve_cay(ds):
    ra = []
    for n in ds:
        ten, khi, _ = doc_luat(n)
        lui = "  " * len(n.relative_to(AGENT).parts)
        if n != AGENT:
            ra.append(f"{lui}{ma_nut(n)}: {ten}" + (f". {khi}" if khi else ""))
        ra += [f"{lui}  skill {k}: {m}" for k, (_, m) in skill_cua(n).items()]
    return "\n".join(ra)


def hoi_model(de):
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    with tempfile.TemporaryDirectory() as tam:          # không nạp cấu hình, luật hay hook nào
        r = subprocess.run([claude, "-p", de, "--model", "haiku", "--system-prompt", VAI, "--setting-sources", "", "--disable-slash-commands",
                            "--strict-mcp-config", "--tools", "", "--no-session-persistence"], cwd=tam, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=15, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})
    m = re.search(r"\{.*\}", r.stdout, re.S)
    return json.loads(m[0]) if m else {}


NHO = 34000        # ký tự. Đã đo với 214 luật và 64 skill (33.000 ký tự): đưa hết thì làm đúng luật ngang với để AI chọn, mà không phải chờ 2 giây mỗi tin nhắn


def khoi_viec(ds):
    """{ngăn: đoạn chữ gồm luật, dữ liệu, cách làm của ngăn đó}."""
    nghi, kq, tep_cua_n = tep_nghi(), {}, {}
    for p in tep_du_lieu():
        if not trong(p, THA):
            tep_cua_n.setdefault(nut_cua(p), []).append(p.relative_to(AGENT).as_posix())
    for n in ds:
        ten, khi, luat = doc_luat(n)
        tep = tep_cua_n.get(n, [])
        o = ([f"- {x}" for x in luat] if n != AGENT else []) + (["Dữ liệu: " + ", ".join(t + (" (ĐANG NGHI TRÙNG HOẶC LỖI THỜI, người dùng chưa xác nhận: dùng thì phải nói rõ)" if t in nghi else "") for t in tep[:15]) + (f" và {len(tep) - 15} tệp khác" if len(tep) > 15 else "")] if tep else []) + \
            [f"Cách làm có sẵn, mở trước khi làm: {p.relative_to(AGENT)} ({m})" for p, m in skill_cua(n).values()]
        if o or n != AGENT:
            kq[ma_nut(n)] = f"[{ten_day_du(n) if n != AGENT else 'Dùng chung'}]" + (f" khi: {khi}" if khi else "") + "".join("\n" + x for x in o)
    return kq


def nho_gon(ds, khoi):
    """Cây còn nhỏ, và không ngăn nào có lệnh cấm riêng cần biết chắc đang làm việc gì."""
    rieng = {ma_nut(n) for n in ds[1:]} | {k for n in ds for k in skill_cua(n)}
    return sum(map(len, khoi.values())) <= NHO and not any(cap == "CAM" and bang & rieng for _, cap, bang, _ in bang_phep())


def doi_viec(ph, n, ra):
    """Phiên chuyển sang ngăn n: dự án của việc cũ để đó, quay lại thì mở lại. Gọi bên trong khoa()."""
    if ma_nut(n) == ph["viec"]:
        return
    ph["theo"][ph["viec"]] = ph["du_an"]
    ph["viec"], cu = ma_nut(n), ph["du_an"]
    ph["du_an"] = ph["theo"].get(ph["viec"])
    f = folder_du_an(cu) if cu and not ph["du_an"] else None
    if f and nut_cua(f) == n:
        ph["du_an"] = cu
    elif f and (f / "trang-thai.md").is_file() and (f / "trang-thai.md").stat().st_mtime >= ph["luot"] - 0.02:
        # Tin nhắn có kèm tệp thì dự án được mở ngay lúc nhận tin, trước khi biết là việc gì: đưa về đúng ngăn
        dich = n / "_du-an" / f.parent.parent.name / f.parent.name / f.name
        dich.parent.mkdir(parents=True, exist_ok=True)
        f.rename(dich)
        ph["du_an"] = cu
        ph["theo"] = {k: v for k, v in ph["theo"].items() if v != cu}
        ra.append(f"Dự án vừa mở được chuyển sang {dich.relative_to(AGENT)}/. Bản chép của tệp người dùng đưa nằm ở {dich.relative_to(AGENT)}/ben-ngoai/, dùng đường dẫn này. Bản gốc trên máy họ vẫn ở chỗ cũ, không ai đụng tới.")


def dua_het(d, sid, ds, khoi):
    """Cây nhỏ: đưa luật của mọi việc một lần, kèm danh sách dữ liệu và skill. Không gọi AI nên không làm người dùng chờ."""
    ra, viec = [], theo_tu_khoa(d["prompt"])[:3]
    if noi_ := [f"\"{x}\" ({ten_day_du(n)}) nới hơn \"{t}\"" for n in ds for x in doc_luat(n)[2] if (t := luat_noi([y for m in duong_len(n)[:-1] for y in doc_luat(m)[2]], x))]:
        khoi = {**khoi, "!": "Code thấy luật tầng dưới nới hơn tầng trên, phải theo tầng trên và báo người dùng: " + "; ".join(noi_)}
    with khoa():
        ph = doc_phien(sid)
        cu, moi = ph.get("cay_da_dua") or {}, {k: ma_bam(v) for k, v in khoi.items()}
        if doi := [k for k in moi if cu.get(k) != moi[k]]:          # mỗi phiên một lần, về sau chỉ đưa phần vừa đổi
            ra.append(("Phần luật và dữ liệu vừa đổi, thay cho bản đã đưa:" if cu else "Các việc của người dùng, kèm luật và dữ liệu. Chỉ áp dụng phần của việc đang làm và các việc cha của nó. "
                       "Tầng trên lớn hơn, tầng dưới chỉ được siết thêm:") + "\n" + "\n".join(khoi[k] for k in doi))
        if bo := [k for k in cu if k not in moi and k != "!"]:
            ra.append("Các việc này vừa được đổi tên hoặc bỏ, luật cũ của chúng không còn dùng: " + ", ".join(bo))
        ph["cay_da_dua"] = moi
        for n in viec:
            for k, (p, _) in skill_cua(n).items() if len(skill_cua(n)) == 1 else ():
                if k not in ph["da_nap"]:
                    ph["da_nap"].append(k); ph["skill"] = list(dict.fromkeys([*ph["skill"], k]))
                    ra.append(f"Cách làm, skill {k}:\n" + re.sub(r"\A---\n.*?\n---\n", "", p.read_text(errors="replace"), flags=re.S).strip()[:4000])
        ph["ngan"] = list(dict.fromkeys([*ph["ngan"], *(ma_nut(m) for n in viec for m in duong_len(n)[1:])]))
        if viec and ph["viec"] not in [ma_nut(n) for n in viec]:
            doi_viec(ph, viec[0], ra)
        ghi_json(tep_phien(sid), ph)
    if ra:
        print("\n\n".join(ra))


def gan_nhat(x):
    """Ngăn x. AI hay nghĩ thêm ngăn con không có thật, khi đó lấy ngăn cha gần nhất."""
    x = x.strip("/ ")
    while x and not nut(x):
        x = x.rpartition("/")[0]
    return nut(x) if x else None


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid, ds = d["session_id"], cac_nut()
    if len(ds) == 1 and not skill_cua(AGENT) or (tra_bang("tiep-tan", []) or ("",))[0] == "CAM":
        return
    ph, chon, loi, dau = doc_phien(sid), {}, None, time.time()
    khoi = khoi_viec(ds)
    if nho_gon(ds, khoi):
        return dua_het(d, sid, ds, khoi)
    truoc = [f"Người dùng: {l[:500]}" for _, l in ph["de_bai"][-3:] if l != d["prompt"]] + ([f"Trợ lý: {ph['tra_loi']}"] if ph.get("tra_loi") else [])
    try:
        chon = hoi_model(DE.format(cay=ve_cay(ds), truoc="\n".join(truoc) or "(không có)", loi=d["prompt"][:4000]))
    except (subprocess.TimeoutExpired, OSError, ValueError) as e:
        loi = type(e).__name__
    lay = lambda k: [str(x) for x in (chon.get(k) if isinstance(chon.get(k), list) else [chon[k]] if chon.get(k) else [])]
    hoi = str(chon.get("hoi") or "").strip()[:400]
    viec = [] if hoi else [n for n in dict.fromkeys(gan_nhat(x) for x in lay("viec")) if n and n != AGENT][:2]
    # Code đỡ cho AI: cụm từ của ngăn nằm nguyên trong lời nhắn mà AI chọn sót thì thêm vào. Thừa luật còn hơn thiếu luật
    if not hoi:
        viec += [n for n in theo_tu_khoa(d["prompt"]) if not any(n == m or n in m.parents or m in n.parents for m in viec)][:max(0, 3 - len(viec))]
    tren = list(dict.fromkeys(x for n in viec for x in duong_len(n))) or [AGENT]
    co = {k: v for n in tren for k, v in skill_cua(n).items()}
    sk = [] if hoi else [k for k in dict.fromkeys(lay("skill")) if k in co][:3]
    for n in viec:                  # ngăn chỉ có đúng một skill thì đó là cách làm của ngăn
        if len(s := skill_cua(n)) == 1 and not set(sk) & set(s):
            sk += list(s)
    ra = []
    if viec:
        ra.append("Việc này thuộc: " + "; ".join(ten_day_du(n) for n in viec) + ".")
        dl = [str(p.relative_to(AGENT)) for n in reversed(tren) for p in tep_du_lieu() if trong(p, n / "_du-lieu") or p.parent == n]
        if dl:
            nghi = tep_nghi()
            ra.append("Dữ liệu của nhánh này: " + ", ".join(x + (" (ĐANG NGHI TRÙNG HOẶC LỖI THỜI, người dùng chưa xác nhận: dùng thì phải nói rõ)" if x in nghi else "") for x in dl[:15]) + ". Không thấy ở đây thì tìm cả cây trước khi nói là không có.")
    luat = [(ten_day_du(n), l) for n in tren if n != AGENT and (l := doc_luat(n)[2])]
    if luat:
        ra.append("Luật của người dùng, tầng trên trước. Tầng trên lớn hơn, tầng dưới chỉ được siết thêm. Hai tầng trái nhau thì theo tầng trên và báo người dùng:\n" +
                  "\n".join(f"[{t}]\n" + "\n".join(f"- {x}" for x in l) for t, l in luat))
    if noi := [f"\"{x}\" ({ten_day_du(n)}) nới hơn \"{t}\"" for n in tren for x in doc_luat(n)[2] if (t := luat_noi([y for m in duong_len(n)[:-1] for y in doc_luat(m)[2]], x))]:
        ra.append("Code thấy luật tầng dưới nới hơn tầng trên, phải theo tầng trên và báo người dùng: " + "; ".join(noi))
    for k in sk:
        if k in ph["da_nap"]:
            ra.append(f"Vẫn làm theo skill {k} đã đưa ở trên.")
            continue
        chu, o = re.sub(r"\A---\n.*?\n---\n", "", co[k][0].read_text(errors="replace"), flags=re.S).strip(), co[k][0].relative_to(AGENT)
        ra.append(f"Cách làm, skill {k} ({'đã có đủ ở đây, không cần mở lại' if len(chu) <= 4000 else f'đây mới là phần đầu, đọc tiếp ở {o}'}; tệp kèm theo nằm ở {o.parent}/):\n" + chu[:4000])
    if hoi:
        ra.append("Yêu cầu có thể là nhiều việc khác nhau. Đừng đoán, hỏi người dùng một câu kèm lựa chọn: " + hoi)
    with khoa():
        ph = doc_phien(sid)
        ph["skill"] = list(dict.fromkeys([*ph["skill"], *sk]))
        ph["da_nap"] = list(dict.fromkeys([*ph["da_nap"], *sk]))
        ph["ngan"] = list(dict.fromkeys([*ph["ngan"], *(ma_nut(n) for n in tren if n != AGENT)]))
        if viec:
            doi_viec(ph, viec[0], ra)
        ghi_json(tep_phien(sid), ph)
    ghi_nhat_ky({**d, "tool_name": "tiep-tan", "tool_input": d["prompt"][:300]}, "loi" if loi else "chon", ly_do=loi,
                ket_qua=json.dumps({"viec": [ma_nut(n) for n in viec], "skill": sk, "luat": [x for _, l in luat for x in l], "hoi": hoi, "giay": round(time.time() - dau, 1)}, ensure_ascii=False))
    if ra:
        print("\n\n".join(ra))


main()
