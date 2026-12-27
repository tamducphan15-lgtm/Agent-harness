"""Stop. Tự truy nguồn các con số và kiểm tệp được nhắc tới có thật. Nhắc agent tối đa một lần mỗi lượt, còn lại báo người dùng."""
import json, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from so import *
from giu_cay import nhan_du_an
from sap_xep import goi_neu_can


def kiem(sid, ph, f, cuoi):
    """(các vấn đề, {tệp: {số: nguồn}})."""
    vd, nguon, kho = [], {}, doc_kho([sid, ph["du_an"]])
    nho = [x for _, l in ph["de_bai"][-3:] for x in moi_so(l)]
    tep = [p for p in sorted(f.iterdir()) if p.is_file() and not p.is_symlink() and p.stat().st_mtime >= ph["luot"]
           and p.name not in TEP_HE_THONG | {"nguon.md"} and p.suffix.lower() in (".md", ".txt", ".docx", ".pptx")] if f else []
    for p in tep:
        try:
            chu = doc_chu(p)
        except (zipfile.BadZipFile, KeyError):
            vd.append(f"{p.name} hỏng, không mở được")
            continue
        vd += [f"{p.name} phạm luật: {x}" for x in soat_luat(chu or "")]
        la, nguon[p.name] = soat_so(chu or "", kho, ty_le(), nho)
        if la:
            vd.append(f"{p.name} có số chưa rõ nguồn: {', '.join(la[:12])}")
    # Số trong câu trả lời: số đã nằm trong tệp vừa kiểm thì thôi
    for ds in nguon.values():
        for ten in ds:
            for v in moi_so(ten):
                kho.setdefault(v, "tệp kết quả")
    if la := soat_so(cuoi, kho, ty_le(), nho)[0]:
        vd.append(f"câu trả lời có số chưa rõ nguồn: {', '.join(la[:12])}")
    # Đoạn trích trong câu trả lời thường là bản nháp gửi khách
    vd += [f"đoạn nháp phạm luật: {x}" for x in soat_luat("\n".join(d.lstrip("> ") for d in cuoi.splitlines() if d.lstrip().startswith(">")))]
    # Tệp được nhắc như kết quả mà không có thật
    neu = set(re.findall(r"[\w.()-]+\.(?:docx|xlsx|pptx|pdf)\b", cuoi))
    if neu:
        co = {p.name for p in AGENT.rglob("*") if p.is_file()} | set(re.findall(r"[\w.()-]+\.\w+", " ".join(l for _, l in ph["de_bai"])))
        if thieu := sorted(n for n in neu if not any(c == n or c.endswith(n) for c in co)):
            vd.append("câu trả lời nhắc tới tệp không có thật: " + ", ".join(thieu))
    return vd, nguon


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid = d["session_id"]
    with khoa():
        ph = doc_phien(sid)
        kd = khoa_dem(ph, sid)
        if (c := doc_dem(kd)["code"]) and not c["xong"]:
            don_sau_code(sid, kd)
        ph = doc_phien(sid)
        f = folder_du_an(ph["du_an"])
        if ph["chi_doc"]:
            return
        cuoi = d.get("last_assistant_message") or ""
        ph["tra_loi"] = " ".join(che(cuoi).split())[-700:]        # để tiếp tân hiểu câu nối tiếp ở lượt sau
        ghi_json(tep_phien(sid), ph)
        vd, nguon = kiem(sid, ph, f, cuoi)
        # Nguồn của từng số do hook ghi, không lấy từ lời agent
        if f and any(nguon.values()):
            cu = (f / "nguon.md").read_text() if (f / "nguon.md").is_file() and not (f / "nguon.md").is_symlink() else ""
            phan = {m[1]: m[0] for m in re.finditer(r"(?ms)^## (.+?)$.*?(?=^## |\Z)", cu)}
            for ten, ds in nguon.items():
                phan[ten] = f"## {ten}\n" + "".join(f"- {s}: {n}\n" for s, n in ds.items()) + "\n"
            ghi_tep(f / "nguon.md", "# Nguồn của các con số (hook tự ghi)\n\n" + "".join(phan.values()))
        if f:           # để phiên sau làm tiếp dự án này vẫn truy được nguồn
            p, moi = LOGS / "so" / f"{ph['du_an']}.json", doc_json(LOGS / "so" / f"{sid}.json", {"kho": {}})["kho"]
            ghi_json(p, {"kho": {**moi, **doc_json(p, {"kho": {}})["kho"]}})
        ra = {}
        if vd and not ph["da_nhac"]:
            ph["da_nhac"] = True
            ghi_json(tep_phien(sid), ph)
            ra = {"decision": "block", "reason": "Soát tự động trước khi trả lời người dùng:\n- " + "\n- ".join(vd) +
                  "\nPhạm luật thì sửa. Với mỗi số: mở lại nguồn hoặc tính lại bằng code, sai thì sửa, là ước lượng hoặc kiến thức chung thì nói rõ như vậy. "
                  "Sau đó viết lại trọn câu trả lời cho người dùng như thể đây là lần đầu, không nhắc tới lần soát này."}
        elif vd:
            ra["systemMessage"] = "Bạn nên tự kiểm: " + "; ".join(vd)
    if not ra.get("decision"):
        nhan_du_an(f)
        goi_neu_can()               # người dùng vừa thả thêm tệp giữa phiên thì cũng rà
    if ra:
        ghi_nhat_ky(d, "tra lai" if ra.get("decision") else "cho dung", ket_qua=ra.get("reason") or ra["systemMessage"])
        print(json.dumps(ra, ensure_ascii=False))


main()
