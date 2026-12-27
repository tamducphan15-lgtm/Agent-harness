"""Stop. Hồ sơ ghi 'xong' mà chưa đạt thì bắt làm tiếp, tối đa 3 lần."""
import json, os, re, sys, zipfile
from decimal import Decimal
from xml.etree import ElementTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

MUC = ("ket qua:", "chua lam duoc hoac lam khac yeu cau:", "can ban quyet:")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def cac_dong(p):
    """Các dòng chữ của tệp, hoặc None nếu không tự đọc được loại tệp này."""
    if p.suffix.lower() in (".md", ".txt", ".csv"):
        return p.read_text(errors="replace").splitlines()
    if p.suffix.lower() == ".docx":
        goc = ElementTree.fromstring(zipfile.ZipFile(p).read("word/document.xml"))
        for dong in list(goc.iter(W + "tr")):       # một hàng bảng tính là một dòng
            chu = " ".join(t.text or "" for t in dong.iter(W + "t"))
            dong.clear()
            ElementTree.SubElement(ElementTree.SubElement(dong, W + "p"), W + "t").text = chu
        return ["".join(t.text or "" for t in q.iter(W + "t")) for q in goc.iter(W + "p")]


def gia_tri(s):
    """Các cách hiểu một số: kiểu Việt 1.250,5 và kiểu Anh 1,250.5."""
    s = s.rstrip(".,")
    return {Decimal(s.replace(ngan, "").replace(le, ".")) for ngan, le in ((".", ","), (",", ".")) if s.count(le) <= 1}


def loi_nguon(dong, tinh, code):
    """Lý do dòng này thiếu nguồn, hoặc None."""
    nguon = re.findall(r"\[([^\[\]]+)\]", dong)
    chu = re.sub(r"\[[^\[\]]*\]", " ", dong)
    chu = re.sub(r"^\s*(#.*|\d+[.)]\s)", " ", chu)                          # tiêu đề, số thứ tự
    chu = re.sub(r"\b[A-Z]+-\d+\b|\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(/\d{4})?\b", " ", chu)  # mã, ngày
    so = re.findall(r"\d[\d.,]*", chu)
    if not so:
        return None
    ma_bang = {m.split(":")[-1] for m, *_ in bang_phep()}
    for n in nguon:
        dau, _, sau = (s.strip() for s in n.partition(","))
        if khong_dau(dau).lower() == "script tinh":
            if set().union(*map(gia_tri, so)) & {Decimal(t) for t in tinh}:
                return None
            return "ghi [script tính] nhưng không có số nào trùng kết quả của cong-cu/tinh"
        if dau == "chay-code":
            if set().union(*map(gia_tri, so)) & set().union(*map(gia_tri, code)):
                return None
            return "ghi [chay-code] nhưng không có số nào trùng với số code đã in ra"
        if khong_dau(dau).lower() == "ban noi" and re.search(r"\d", sau):
            return None
        if dau in ma_bang and re.search(r"\d{1,2}:\d\d", sau):
            return None
        if sau and ".." not in dau and (THE / f"{dau}.md").is_file():
            return None
    return "có số nhưng thiếu nguồn hợp lệ"


def kiem(f, loai, cuoi, x):
    """(các lỗi, các tệp không tự kiểm được)."""
    loi, bo_qua = [], []
    tep = [p for p in sorted(f.iterdir()) if p.is_file() and not p.is_symlink() and p.name not in TEP_HE_THONG and not p.match("phieu-*.json")]
    for t in doc_json(CANH / "bo-thu" / loai / "kiem.json", {}).get("tep_ket_qua", []):
        if not (f / t).is_file():
            loi.append(f"thiếu tệp kết quả {t}")
    nguon = [(p.name, cac_dong(p)) for p in tep] or [("câu trả lời", cuoi.splitlines())]
    for ten, dong in nguon:
        if dong is None:
            bo_qua.append(ten)
        for i, s in enumerate(dong or [], 1):
            if ly := loi_nguon(s, x["tinh"], x["so_code"]):
                loi.append(f"{ten} dòng {i}: {ly}: {s.strip()[:80]}")
    phang = re.sub(r"[*_#`]", "", khong_dau(cuoi)).lower()
    for m in MUC:
        if m not in phang:
            loi.append(f"báo cáo thiếu mục '{m}' (cần đủ: Kết quả: / Chưa làm được hoặc làm khác yêu cầu: / Cần bạn quyết:)")
    return loi, bo_qua


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    ph = doc_phien(d["session_id"])
    ma, f = ph["ho_so"], folder_ho_so(ph["ho_so"])
    if not f or ph["chi_doc"]:
        return
    with khoa():
        if (c := doc_dem(ma)["code"]) and not c["xong"]:
            don_sau_code(d["session_id"], ma)
    tt = f / "trang-thai.md"
    ghi = dau_tep(tt).get("trang-thai", "(không đọc được)")
    ra = {}
    if ghi != "xong":                                                       # 1
        ra["systemMessage"] = f"{ma}: {ghi}"
    else:
        loi, bo_qua = kiem(f, ph["loai"], d.get("last_assistant_message") or "", doc_dem(ma))
        with khoa():
            x = doc_dem(ma)
            if not loi:                                                     # 2
                ra["systemMessage"] = f"{ma}: xong, đã qua phép kiểm" + (
                    f". Không tự kiểm được: {', '.join(bo_qua)}" if bo_qua else "")
                x["tra_lai"] = 0
            elif x["tra_lai"] >= 3:                                         # 3
                ghi_tep(tt, re.sub(r"(?m)^trang-thai:.*$", "trang-thai: chua-dat", tt.read_text(), count=1))
                ra["systemMessage"] = f"{ma}: CHƯA ĐẠT sau 3 lần trả lại. " + "; ".join(loi[:5])
                x["tra_lai"] = 0
            else:                                                           # 4
                x["tra_lai"] += 1
                ra = {"decision": "block", "reason": "Chưa đạt, chưa được báo xong:\n- " + "\n- ".join(loi[:10]) +
                      "\nSửa tiếp, hoặc đổi trang-thai thành chua-dat và báo rõ phần chưa đạt."}
            ghi_json(tep_dem(ma), x)
    ghi_nhat_ky(d, "tra lai" if ra.get("decision") else "cho dung", ket_qua=ra.get("reason") or ra["systemMessage"])
    print(json.dumps(ra, ensure_ascii=False))


main()
