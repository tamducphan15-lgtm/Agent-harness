"""Tự truy nguồn của con số: số nào không có trong dữ liệu, lời người dùng, kết quả công cụ, và cũng không tính ra được từ các số đó."""
import html, re, zipfile
from decimal import Decimal, DivisionByZero, InvalidOperation
from itertools import accumulate
from chung import *

DON_VI = {"nghìn": 3, "ngàn": 3, "k": 3, "triệu": 6, "tr": 6, "tỷ": 9, "tỉ": 9}
MAU = re.compile(r"(?<![\w.,/-])(\d+(?:[.,]\d+)*)(?:\s*(%|nghìn|ngàn|triệu|tỷ|tỉ|tr\b|k\b|ngày|tháng|năm|tuần|km|kg|cm|mm|đồng|đ\b))?", re.I)


def gia_tri(s):
    """Các cách hiểu một số: kiểu Việt 1.250,5 và kiểu Anh 1,250.5."""
    s = s.rstrip(".,")
    return {Decimal(s.replace(ngan, "").replace(le, ".")).normalize() for ngan, le in ((".", ","), (",", ".")) if s.count(le) <= 1}


def cac_so(chu):
    """[(chữ như trong tệp, {giá trị}, sai số cho phép)]. Bỏ ngày, mã, số thứ tự và các số nhỏ không có đơn vị."""
    chu = re.sub(r"https?://\S+|\S+@\S+|`[^`]*`", " ", chu)
    chu = re.sub(r"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b|\b\d{1,2}/\d{4}\b|\b\d{1,2}(:\d\d|h\d*)\b", " ", chu)
    chu = re.sub(r"(?i)\b(ngày|tuần|tháng|quý|năm|bước|mục|dòng|trang|điều|khoản)\s+\d+\b(?![.,]\d)", " ", chu)
    ra = []
    for m in MAU.finditer(chu):
        dv = (m[2] or "").lower()
        try:
            v = gia_tri(m[1])
        except InvalidOperation:
            continue
        if not dv and (max(v) < 1000 or re.fullmatch(r"(19|20)\d\d", m[1])):
            continue
        le = len(m[1].rstrip(".,").split(",")[-1]) if "," in m[1].rstrip(".,") else 0
        mu = DON_VI.get(dv, 0)
        sai = Decimal(5).scaleb(mu - 1 - le) if mu or dv == "%" else Decimal(0)
        ra.append((m[0].strip().rstrip(".,"), {x.scaleb(mu) for x in v}, sai))
    return ra


def moi_so(chu, toi_da=20000):
    """Mọi giá trị trong một nguồn, kể cả số nhỏ."""
    kq = set()
    ds = re.findall(r"\d[\d.,]*", chu)[:toi_da]
    # "10,103400000" trong CSV là hai cột, không phải một số
    ds += [m for s in ds if "," in s and not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|[\d.]+,\d{1,2}", s.rstrip(".,")) for m in s.split(",") if m]
    for s in ds:
        try:
            kq |= gia_tri(s)
        except InvalidOperation:
            pass
    for _, v, sai in cac_so(chu[:200000]):
        if sai:
            kq |= v
    return kq


def tinh_ra(tim, sai, co):
    """Số cần tìm có phải kết quả một phép tính giữa các số trong co không."""
    if max(tim) < 1000 and not sai:         # "24 tháng", "30 ngày" phải có trong nguồn, không suy ra được
        return False
    khop = lambda x: any(abs(x - t) <= max(sai, Decimal("0.5") if abs(t) >= 1000 else Decimal("0.005")) for t in tim)
    ds = list(dict.fromkeys(co))[:90]
    for d in range(len(ds)):                                     # tổng của các số đứng liền nhau
        if any(khop(x) for x in list(accumulate(ds[d:d + 40]))[1:]):
            return True
    tram = Decimal(100)
    for a in ds:
        for b in ds:
            try:
                if any(khop(x) for x in (a * b, a + b, a - b, a / b, a * b / tram, a * (tram - b) / tram, a * (tram + b) / tram,
                                         a / b * tram, abs(a - b) / b * tram)):
                    return True
            except (DivisionByZero, InvalidOperation):
                pass
    return False


def soat_so(chu, kho, ty_le={}, so_luong=()):
    """(các số không rõ nguồn, {số: nguồn}). kho: {giá trị: nguồn}. so_luong: các số trong lời người dùng."""
    ds, biet, nguon = cac_so(chu), [*ty_le, *so_luong], {}
    # Đơn giá trong nguồn nhân số lượng người dùng đưa, có hoặc không cộng thuế, trừ chiết khấu
    he_so = [(n * (100 + dau * p)) / 100 for n in {Decimal(1), *so_luong} if n > 0 for p, dau in {Decimal(0): 1, **dict(ty_le)}.items() if dau and p < 100]
    for ten, v, sai in ds:
        g = next((x for x in v if x in kho), None)
        if g is None and sai:
            g = next((x for x in kho if any(abs(x - t) <= sai for t in v)), None) if len(kho) < 5000 else None
        n = next((h for h in he_so if g is None and h != 1 for x in v if x >= 1000 and (x / h).normalize() in kho), None)
        if g is not None:
            nguon[ten] = kho[g]
            biet.append(g)
        elif n:
            nguon[ten] = "tính từ đơn giá trong nguồn"
            biet += list(v)
    biet += [x for x in moi_so(chu, 400) if x < 1000 and x in kho]
    con = [d for d in ds if d[0] not in nguon]
    while con:
        ra = [d for d in con if tinh_ra(d[1], d[2], biet)]
        if not ra:
            break
        for ten, v, _ in ra:
            nguon[ten] = "tính từ các số khác"
            biet += list(v)
        con = [d for d in con if d not in ra]
    return list(dict.fromkeys(d[0] for d in con)), nguon


def doc_chu(p):
    """Chữ trong tệp kết quả, mỗi đoạn hoặc hàng bảng một dòng. None nếu không đọc được loại này."""
    duoi = p.suffix.lower()
    if duoi in (".md", ".txt"):
        return p.read_text(errors="replace")
    if duoi in (".docx", ".pptx"):
        with zipfile.ZipFile(p) as z:
            xml = [i for i in z.infolist() if re.fullmatch(r"word/document\d*\.xml|ppt/slides/slide\d+\.xml", i.filename)]
            if sum(i.file_size for i in xml) > 50_000_000:
                return None
            s = "\n".join(z.read(i).decode("utf-8", "replace") for i in xml)
        s = re.sub(r"</w:tr>|</a:tr>", "\n", re.sub(r"</w:tc>|</a:tc>", " | ", re.sub(r"</(w|a):p>(?!</\1:tc>)", "\n", s)))
        return html.unescape(re.sub(r"<[^>]+>", "", s))


def tep_nguon():
    """Tệp chữ mà người dùng đã duyệt: dữ liệu, luật, skill."""
    ds = [p for n in cac_nut() for p in (n / "LUAT.md", *(n / "_skill").rglob("*"))] + tep_du_lieu()
    return [p for p in ds if p.is_file() and p.suffix.lower() in (".md", ".txt", ".csv") and p.stat().st_size < 5_000_000]


def doc_kho(cac_khoa):
    """Kho số của việc này: lời người dùng, kết quả công cụ, và mọi tệp người dùng đã duyệt."""
    kho, nho = {}, LOGS / "so" / "_du-lieu.json"
    cu, moi = doc_json(nho, {}), {}
    for p in tep_nguon():
        ten, moc = str(p.relative_to(AGENT)), p.stat().st_mtime_ns
        moi[ten] = cu[ten] if ten in cu and cu[ten][0] == moc else [moc, [str(v) for v in moi_so(p.read_text(errors="replace"))]]
        for v in moi[ten][1]:
            kho.setdefault(Decimal(v), ten)
    if moi != cu:
        ghi_json(nho, moi)
    for k in filter(None, cac_khoa):
        for v, n in doc_json(LOGS / "so" / f"{k}.json", {}).get("kho", {}).items():
            kho.setdefault(Decimal(v), n)
    return kho


def ty_le():
    """{tỷ lệ: dấu} trong tệp nguồn: thuế, phí thì cộng (1), giảm giá, chiết khấu thì trừ (-1), không rõ thì 0."""
    kq = {}
    for p in tep_nguon():
        for m in re.finditer(r"([^%\n]{0,40}?)(\d[\d.,]*)\s*%", p.read_text(errors="replace").lower()):
            tu = re.findall(r"vat|thuế|phí|tăng|giảm|chiết khấu|khuyến mãi", m[1])
            for v in gia_tri(m[2]):
                kq.setdefault(v, 0 if not tu else 1 if tu[-1] in ("vat", "thuế", "phí", "tăng") else -1)
    return dict(list(kq.items())[:20])


def them_kho(sid, chu, nguon):
    """Thêm số từ một nguồn, trừ số do chính agent tự gõ ra trước đó."""
    p = LOGS / "so" / f"{sid}.json"
    x = doc_json(p, {"kho": {}, "tu_go": []})
    tu = set(x["tu_go"]) if nguon != "bạn nói" else set()
    for v in moi_so(chu[:400000]):
        if str(v) not in tu and len(x["kho"]) < 40000:
            x["kho"].setdefault(str(v), nguon)
    ghi_json(p, x)


def ghi_tu_go(sid, chu):
    """Nhớ các số agent gõ vào tệp hay code mà lúc đó chưa có nguồn, để việc in ra lại không biến chúng thành nguồn."""
    p = LOGS / "so" / f"{sid}.json"
    x, kho = doc_json(p, {"kho": {}, "tu_go": []}), doc_kho([sid])
    x["tu_go"] = list(dict.fromkeys(x["tu_go"] + [str(v) for v in moi_so(chu[:200000], 5000) if v >= 1000 and v not in kho]))[-5000:]
    ghi_json(p, x)
