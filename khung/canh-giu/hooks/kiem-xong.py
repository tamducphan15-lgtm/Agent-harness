"""Stop. Tự truy nguồn các con số và kiểm tệp được nhắc tới có thật. Nhắc agent tối đa một lần mỗi lượt, còn lại báo người dùng."""
import contextlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from so import *
from giu_cay import nhan_du_an
from sap_xep import goi_neu_can
from soi_so import soi


def trich(cuoi):
    """Đoạn trích trong câu trả lời thường là bản nháp gửi khách."""
    return "\n".join(d.lstrip("> ") for d in cuoi.splitlines() if d.lstrip().startswith(">"))


def tep_moi(ph, f):
    return [p for p in sorted(f.iterdir()) if p.is_file() and not p.is_symlink() and p.stat().st_mtime >= ph["luot"]
            and p.name not in TEP_HE_THONG | {"nguon.md"} and p.suffix.lower() in (".md", ".txt", ".docx", ".pptx", ".xlsx", ".pdf")] if f else []


def vuot_muc(ph, cuoi):
    """Khoá theo số với bản nháp và tệp vừa làm. Chỉ tốn một lượt AI nhỏ khi người dùng có khoá loại này."""
    ds = khoa_so()
    chu = "\n".join([trich(cuoi), *map(chu_luu, tep_moi(ph, folder_du_an(ph["du_an"])))]).strip() if ds else ""
    try:
        return [f"\"{c}\" là mức {v}, vượt giới hạn {t}" for c, v, t in soi(chu, ds)] if chu else []
    except Exception:           # AI không trả lời được: lúc gửi còn soi lần nữa
        return []


def kiem(sid, ph, f, cuoi):
    """(các vấn đề, {tệp: {số: nguồn}})."""
    vd, nguon, kho = [], {}, doc_kho([sid, ph["du_an"]])
    nho = [x for _, l in ph["de_bai"][-3:] for x in moi_so(l)]
    lan = "\n".join(l for _, l in ph["de_bai"][-6:])
    nho += cach_ngay(lan, cuoi)
    for v in tong_don(lan, cuoi, ty_le()):
        kho.setdefault(v, "tính từ đơn giá trong nguồn")
    for p in tep_moi(ph, f):
        try:
            chu = doc_chu(p)
        except Exception:
            vd.append(f"{p.name} hỏng, không mở được")
            continue
        vd += [f"{p.name} phạm luật: {x}" for x in soat_luat(chu or "")] + [f"{p.name} tính sai: {x}" for x in tinh_sai(chu or "")]
        if p.suffix.lower() in (".xlsx", ".pdf"):
            continue
        la, nguon[p.name] = soat_so(chu or "", kho, ty_le(), nho)
        if la:
            vd.append(f"{p.name} có số chưa rõ nguồn: {', '.join(la[:12])}")
    vd += [f"đoạn nháp phạm luật: {x}" for x in soat_luat(trich(cuoi))]
    vd += [f"câu trả lời tính sai: {x}" for x in tinh_sai(cuoi)]
    # Tệp được nhắc như kết quả mà không có thật
    neu = {x.lstrip("(.-") for x in re.findall(r"[\w.()-]+\.(?:docx|xlsx|pptx|pdf)\b", cuoi)}
    if neu:
        # Tên có dấu cách, có dấu hay không cũng là một. Tệp thấy trong hộp thư, trong lời người dùng cũng là có thật
        gon = lambda s: re.sub(r"[\s_-]+", "-", khong_dau(s).lower())
        co = "\n".join([gon(p.name) for p in AGENT.rglob("*") if p.is_file()] + [gon(l) for _, l in ph["de_bai"]] +
                       [gon(d) for t in sorted(NHAT_KY.glob("*.jsonl"))[-2:] for d in open(t, errors="replace") if f'"phien": "{sid}"' in d and '"cong_cu": "mcp__' in d and '"PostToolUse"' in d])
        if thieu := sorted(n for n in neu if gon(n) not in co):
            vd.append("câu trả lời nhắc tới tệp không có thật: " + ", ".join(thieu))
    return vd, nguon


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid = d["session_id"]
    vuot = vuot_muc(doc_phien(sid), d.get("last_assistant_message") or "")         # gọi AI thì không giữ khoá, để phiên khác khỏi chờ
    with khoa():
        ph = doc_phien(sid)
        kd = khoa_dem(ph, sid)
        if (c := doc_dem(kd)["code"]) and not c["xong"]:
            don_sau_code(sid, kd)
        ph = doc_phien(sid)
        f = folder_du_an(ph["du_an"])
        cuoi = d.get("last_assistant_message") or ""
        if ph["chi_doc"]:
            ph["dang_do"] = None
            ghi_json(tep_phien(sid), ph)
            ghi_khong_duyet(sid)
            return ghi_nhat_ky(d, "dat", ket_qua=cuoi)
        ph["tra_loi"] = " ".join(che(cuoi).split())[-700:]        # để tiếp tân hiểu câu nối tiếp ở lượt sau
        ph["noi_truoc"], ph["dang_do"] = che(cuoi)[-3000:], None
        ghi_json(tep_phien(sid), ph)
        ghi_khong_duyet(sid)
        ph = doc_phien(sid)
        vd, nguon = kiem(sid, ph, f, cuoi)
        vd += vuot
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
            # Người dùng đã thấy bản vừa rồi, và thấy cả đoạn này: viết cho họ đọc được, và đính chính thẳng thắn
            ra = {"decision": "block", "reason": "Bản vừa rồi có chỗ cần sửa, trợ lý đang sửa lại:\n- " + "\n- ".join(vd) +
                  "\n(Trợ lý: tra hoặc tính lại rồi viết lại trọn bản đúng. Câu đầu nói ngắn gọn đã sửa gì, để người dùng biết bỏ bản trên.)"}
        elif vd:
            ra["systemMessage"] = "Bạn nên tự kiểm: " + "; ".join(vd)
    if not ra.get("decision"):
        nhan_du_an(f)
        goi_neu_can()               # người dùng vừa thả thêm tệp giữa phiên thì cũng rà
    if not ra:          # câu trả lời cũng là một bước: sau này lần lại được đã nói gì
        with contextlib.suppress(OSError):
            ghi_nhat_ky(d, "dat", ket_qua=cuoi)
    if ra:
        ghi_nhat_ky(d, "tra lai" if ra.get("decision") else "cho dung", ket_qua=ra.get("reason") or ra["systemMessage"])
        print(json.dumps(ra, ensure_ascii=False))


main()
