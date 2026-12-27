"""Stop. Hồ sơ ghi 'xong' mà chưa đạt thì bắt làm tiếp, tối đa 3 lần."""
import html, json, os, re, sys, zipfile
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
        for bang in list(goc.iter(W + "tbl")):
            for i, dong in enumerate(bang.findall(W + "tr")):       # một hàng của bảng là một dòng
                o = ["".join(t.text or "" for t in c.iter(W + "t")).strip() for c in dong.findall(W + "tc")]
                if len(o) > 1 and o[0].rstrip(".") == str(i):       # cột số thứ tự
                    o = o[1:]
                dong.clear()
                ElementTree.SubElement(ElementTree.SubElement(dong, W + "p"), W + "t").text = " ".join(o)
        return ["".join(t.text or "" for t in q.iter(W + "t")) for q in goc.iter(W + "p")]


def gia_tri(s):
    """Các cách hiểu một số: kiểu Việt 1.250,5 và kiểu Anh 1,250.5."""
    s = s.rstrip(".,")
    return {Decimal(s.replace(ngan, "").replace(le, ".")) for ngan, le in ((".", ","), (",", ".")) if s.count(le) <= 1}


def cac_so(dong):
    chu = re.sub(r"\[[^\[\]]*\]", " ", dong)
    chu = re.sub(r"^\s*(#.*|\d+[.)]\s)", " ", chu)                          # tiêu đề, số thứ tự
    chu = re.sub(r"\b[A-Z]+-\d+\b|\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(/\d{4})?\b", " ", chu)  # mã, ngày
    chu = re.sub(r"(?i)\b(ngày|tuần|tháng|quý|năm)\s+\d+\b(?![.,]\d)", " ", chu)
    return re.findall(r"\d[\d.,]*", chu)


def co_nguon(dong, x):
    """(giá trị của các số được nhãn trong dòng này bảo chứng, lý do lỗi)."""
    so, kq, ly = cac_so(dong), set(), "có số nhưng thiếu nguồn hợp lệ"
    if not so:
        return kq, None
    for _, loai in nhan_nguon(dong):
        if loai == "khac":
            return set().union(*map(gia_tri, so)), None
        that = {Decimal(t) for t in x["tinh"]} if loai == "tinh" else set().union(*map(gia_tri, x["so_code"]))
        kq |= set().union(*(gia_tri(s) for s in so if gia_tri(s) & that))
        ly = "ghi [script tính] nhưng không có số nào trùng kết quả của cong-cu/tinh" if loai == "tinh" else \
            "ghi [chay-code] nhưng không có số nào trùng với số code đã in ra"
    return kq, None if kq else ly


def nhan_con_sot(p):
    """Nhãn nguồn còn nằm trong tệp Word, Excel, PowerPoint."""
    with zipfile.ZipFile(p) as z:
        xml = [i for i in z.infolist() if i.filename.endswith(".xml")]
        if sum(i.file_size for i in xml) > 50_000_000:
            return []
        return [n for i in xml for n, _ in nhan_nguon(html.unescape(re.sub(r"<[^>]+>", "", z.read(i).decode("utf-8", "replace"))), ca_thieu=True)]


def kiem(f, loai, cuoi, x):
    """(các lỗi, các tệp không tự kiểm được)."""
    loi, bo_qua, phu = [], [], set()
    tep = [p for p in sorted(f.iterdir()) if p.is_file() and not p.is_symlink() and p.name not in TEP_HE_THONG | {"nguon.md"}
           and not p.match("phieu-*.json") and p.suffix.lower() not in (".py", ".js", ".sh")]
    for t in doc_json(CANH / "bo-thu" / loai / "kiem.json", {}).get("tep_ket_qua", []):
        if not (f / t).is_file():
            loi.append(f"thiếu tệp kết quả {t}")
    if (f / "nguon.md").is_file() and not (f / "nguon.md").is_symlink():
        for i, s in enumerate((f / "nguon.md").read_text(errors="replace").splitlines(), 1):
            so, ly = co_nguon(s, x)
            phu |= so
            if ly:
                loi.append(f"nguon.md dòng {i}: {ly}: {s.strip()[:80]}")
    for ten, p in [(p.name, p) for p in tep] or [("câu trả lời", None)]:
        office = p and p.suffix.lower() in (".docx", ".xlsx", ".pptx")
        try:
            sot, dong = nhan_con_sot(p) if office else [], cac_dong(p) if p else cuoi.splitlines()
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
            loi.append(f"{ten}: tệp hỏng, không mở được")
            continue
        if sot:
            loi.append(f"{ten}: còn nhãn nguồn [{sot[0]}]. Bỏ nhãn khỏi tệp, ghi nguồn vào nguon.md")
        if dong is None:
            bo_qua.append(ten)
        for i, s in enumerate(dong or [], 1):
            thieu = [n for n in cac_so(s) if not gia_tri(n) & phu]
            if thieu and not co_nguon(s, x)[0]:
                ly = co_nguon(s, x)[1] if nhan_nguon(s) else f"số {thieu[0].rstrip('.,')} chưa có nguồn" + (" trong nguon.md" if p else "")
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
