"""Người dùng phải nhắc lại một điều. Hiểu câu nào là nhắc lại là việc của trợ lý (nó báo bằng _cong-cu/nhac-lai). Code lo phần còn lại:
nhớ đã mấy lần, đã có luật chưa, nhắc cân nhắc khoá, thử khoá trên chính lỗi vừa rồi, và mỗi điều chỉ đề nghị một lần."""
from chung import *

SO_NHAC = LOGS / "nhac-lai.json"          # [{luc, dieu, lan, de_nghi}]
THUA = CHU_THUA | set("sao vẫn lại cứ còn sai quên thiếu ghi viết dùng để đã dặn nhắc nói rồi cũng nhớ giúp nhé đừng mình bạn anh chị tôi luôn đúng rõ thêm".split())


def giong(dieu, ds):
    """Điều trong ds trùng ý với dieu, hoặc None. Chữ hiếm trong ds nặng hơn chữ chỗ nào cũng có."""
    chu = lambda s: set(re.findall(r"\d+(?:[.,]\d+)*%?|[^\W\d_]+", unicodedata.normalize("NFC", s).lower())) - THUA
    a, bo = chu(dieu), [(x, chu(x)) for x in ds]
    nang = lambda t: 1 / max(1, sum(t in b for _, b in bo))
    tong = lambda s: sum(map(nang, s)) or 1
    kq = [(tong(a & b) / min(tong(a), tong(b)), len(a & b), x) for x, b in bo if a & b]
    diem, chung, x = max(kq, default=(0, 0, None), key=lambda k: k[:2])
    return x if diem >= 0.5 and chung >= min(2, len(a)) else None


def nhac_lai(sid, dieu):
    """Trợ lý vừa báo người dùng nhắc điều này. Trả về việc trợ lý phải làm tiếp. Gọi bên trong khoa()."""
    ds, dieu = doc_json(SO_NHAC, []), " ".join(che(dieu).split())[:300]
    luat = giong(dieu, [x for n in cac_nut() for x in doc_luat(n)[2]])
    cu = giong(luat or dieu, [o["dieu"] for o in ds])
    o = next((o for o in ds if o["dieu"] == cu), None)
    if not o:
        o = {"dieu": luat or dieu, "lan": 1 if luat else 0, "de_nghi": False}         # có luật tức là đã dặn một lần rồi
        ds.append(o)
    o.update(lan=o["lan"] + 1, luc=f"{bay_gio():%Y-%m-%d}")
    khoa_ = o["lan"] >= 2 and not o["de_nghi"]
    o["de_nghi"] = o["de_nghi"] or khoa_
    ghi_json(SO_NHAC, ds[-200:])
    if not khoa_:
        return "Đã ghi sổ. Sửa lỗi là đủ, không cần nói gì về việc ghi sổ." + ("" if o["lan"] >= 2 else " Đây là lần đầu, lần sau còn sai thì code sẽ báo.")
    ph = doc_phien(sid)
    ph["phai_khoa"] = {"dieu": o["dieu"], "luc": bay_gio().timestamp(), "da_thu": False}
    ghi_json(tep_phien(sid), ph)
    return (f"Người dùng đã phải nhắc điều này {o['lan']} lần: \"{o['dieu']}\". Sửa lỗi trước. Khoá bằng code chỉ dành cho điều KHÔNG BAO GIỜ được sai: sai là mất tiền, sai cam kết với khách, sai pháp lý. "
            "Xưng hô, giọng văn, trình bày thì không đề nghị khoá, cũng không cần nói gì thêm. Đúng loại không được sai thì đề nghị: ghi dòng khoá vào _cho-duyet/luat-khoa, xong thì gọi riêng _cong-cu/xin-duyet, người dùng quyết. "
            "Dạng `cam | cụm chữ cấm / cụm chữ cấm khác | - | lời nhắc`, `phai-co | cụm chữ phải có / cách viết khác | chỉ khi có chữ này | lời nhắc`, hoặc giới hạn bằng số (%, tiền, ngày) `toi-da | giảm / giảm giá / chiết khấu / bớt | 8% | lời nhắc`, `toi-thieu | cọc / đặt cọc | 30% | lời nhắc`. "
            "Cụm chữ ngắn, kê đủ các cách nói hay gặp (`lắp đặt / lắp / công lắp`), tối đa 8 cụm.")


def ban_sai(ph):
    """Các mẩu chữ có thể là lần làm sai: câu trả lời trước, tệp dự án trước lượt này, thư gửi gần nhất. Phiên mới tinh thì chưa có gì."""
    if not ph.get("truoc"):
        return []
    f = folder_du_an(ph["du_an"])
    tep = [chu_luu(p) for p in f.iterdir() if p.is_file() and not p.is_symlink() and p.name not in TEP_HE_THONG | {"nguon.md"}] if f else []
    return [x[:20000] for x in [ph["truoc"], *tep, *da_lam_ngoai("", 3)] if x]


def thu_khoa(dong):
    """Thử khoá trên thư đã gửi và tệp đã làm: (số cái sẽ bị chặn, tổng số cái)."""
    tep = sorted((p for d in cac_du_an() for p in d.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".docx", ".md", ".txt") and p.name not in TEP_HE_THONG | {"nguon.md"}),
                 key=lambda p: -p.stat().st_mtime)[:40]
    ds = [x for x in [*da_lam_ngoai("", 40), *map(chu_luu, tep)] if x]
    return sum(bool(soat_luat(x, dong)) for x in ds), len(ds)


def loi_khoa(sid, dong):
    """Khoá sắp xin duyệt có chỗ dở: trả về lời nhắc cho trợ lý. Gọi bên trong khoa()."""
    if any(d.strip().startswith("toi-") and not han_so([x.strip() for x in d.split("|")]) for d in dong):
        return "dòng toi-da, toi-thieu sai mẫu. Đủ 4 cột, cột ba là một số kèm đơn vị %, đồng, nghìn, triệu, ngày hoặc tháng, ví dụ `toi-da | giảm giá / chiết khấu | 8% | lời nhắc`"
    if any(len(d.split("|")[1].split(" / ")) > 8 for d in dong if d.count("|") == 3):
        return "dòng khoá quá nhiều cụm chữ, người dùng không đọc nổi. Giữ tối đa 8 cụm. Giới hạn bằng số thì đừng liệt kê từng số, dùng `toi-da | giảm giá / chiết khấu | 8% | lời nhắc` hoặc `toi-thieu | cọc | 30% | lời nhắc`"
    ph = doc_phien(sid)
    pk = ph.get("phai_khoa") or {}
    if pk.get("luc", 0) < ph["luot"] or pk["da_thu"] or not ph.get("ban_sai") or any(soat_luat(x, dong) for x in ph["ban_sai"]):
        return None
    pk["da_thu"] = True
    ghi_json(tep_phien(sid), ph)
    return "code đã thử dòng khoá này trên lần làm sai vừa rồi mà không bắt được. Sửa cụm chữ cho đúng chữ đã viết sai (hoặc cụm chữ bị thiếu) rồi gọi lại. Chắc là đã đúng thì gọi lại lần nữa là được"


def hay_sai():
    """Các điều người dùng từng phải sửa lưng, để phiên mới khỏi lặp lại."""
    return [f"{o['dieu']} ({o['lan']} lần)" for o in sorted(doc_json(SO_NHAC, []), key=lambda o: o["luc"], reverse=True)[:8]]
