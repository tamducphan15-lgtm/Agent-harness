"""Stop. Tự truy nguồn các con số và kiểm tệp được nhắc tới có thật. Nhắc agent tối đa một lần mỗi lượt, còn lại báo người dùng."""
import json, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from so import *
from giu_cay import nhan_du_an
from nhac_lai import quen_khoa
from sap_xep import goi_neu_can


DAN_NHO = re.compile(r"(?i)nhớ giúp|nhớ nhé|nhớ nha|nhớ dùm|ghi nhớ|\btừ giờ\b|\btừ nay\b|\blần sau (?:thì|nhớ|đừng|phải)|đừng bao giờ|\bnạp\b|lưu (?:lại )?(?:vào|làm) (?:kho|dữ liệu)|thay (?:bảng|bản|tệp|file) cũ")
NOI_DA_LAM = re.compile(r"(?im)(?:^|[.!?:]\s+|\b(?:mình|em|tôi)\s+)\W*(?:đã|vừa)\s+(?:gửi (?:thư|mail|email|tin|báo giá|đi|cho)|đặt lịch|tạo lịch|đăng bài|chuyển tiếp|xoá (?:thư|mail|email|lịch)|xóa (?:thư|mail|email|lịch))")


def loi_hua(sid, ph, cuoi):
    """Điều AI nói là đã làm hoặc phải làm, mà code không thấy dấu vết."""
    vd, dan = [], ph["de_bai"][-1][1] if ph["de_bai"] else ""
    chinh = "\n".join(d for d in cuoi.splitlines() if not d.lstrip().startswith(">"))
    if DAN_NHO.search(dan) and "?" not in chinh:
        moi = [p for p in CHO_DUYET.rglob("*") if p.is_file() and p.name not in (".gitkeep", "chuyen-thu-thu", "chuyen-cay") and p.stat().st_ctime >= ph["luot"] - 1] if CHO_DUYET.is_dir() else []
        if not moi and doc_json(LOGS / "xin-duyet-xong.json", {}).get("luc", 0) < ph["luot"]:
            vd.append("người dùng dặn điều cần nhớ lâu hoặc nhờ nạp dữ liệu, nhưng chưa có bản nháp nào trong _cho-duyet/. Đặt bản nháp vào đó, nếu không cần thì nói rõ là chưa lưu lâu dài")
    if NOI_DA_LAM.search(chinh):
        ngoai = False
        for p in sorted(NHAT_KY.glob("*.jsonl"))[-2:]:
            with open(p, errors="replace") as t:
                ngoai = ngoai or any(f'"phien": "{sid}"' in d and '"su_kien": "PostToolUse"' in d and re.search(r'"cap": "R[23]"', d) for d in t)
        if not ngoai:
            vd.append("câu trả lời nói đã gửi, đặt lịch hoặc xoá, nhưng không có lệnh nào như vậy chạy thành công trong cuộc trò chuyện này. Nói lại cho đúng sự thật")
    return vd


def kiem(sid, ph, f, cuoi):
    """(các vấn đề, {tệp: {số: nguồn}})."""
    vd, nguon, kho = [], {}, doc_kho([sid, ph["du_an"]])
    nho = [x for _, l in ph["de_bai"][-3:] for x in moi_so(l)]
    lan = "\n".join(l for _, l in ph["de_bai"][-6:])
    nho += cach_ngay(lan, cuoi)
    for v in tong_don(lan, cuoi, ty_le()):
        kho.setdefault(v, "tính từ đơn giá trong nguồn")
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
    la, tu = soat_so(cuoi, kho, ty_le(), nho)
    if la:
        vd.append(f"câu trả lời có số chưa rõ nguồn: {', '.join(la[:12])}")
    nghi = [x for x in tep_nghi() if x in tu.values() or Path(x).name in cuoi]
    if nghi and not re.search(r"(?i)nghi|lỗi thời|bản cũ|bảng cũ|đã cũ|trùng|xác nhận|bản nào|hết hiệu lực", cuoi):
        vd.append("câu trả lời dùng tệp đang nghi trùng hoặc lỗi thời mà không nói cho người dùng: " + ", ".join(nghi[:4]))
    vd += loi_hua(sid, ph, cuoi) + list(filter(None, [quen_khoa(ph, cuoi)]))
    # Đoạn trích trong câu trả lời thường là bản nháp gửi khách
    vd += [f"đoạn nháp phạm luật: {x}" for x in soat_luat("\n".join(d.lstrip("> ") for d in cuoi.splitlines() if d.lstrip().startswith(">")))]
    # Tệp được nhắc như kết quả mà không có thật
    neu = {x.lstrip("(.-") for x in re.findall(r"[\w.()-]+\.(?:docx|xlsx|pptx|pdf)\b", cuoi)}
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
        ph["truoc"] = che(cuoi)[:6000]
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
