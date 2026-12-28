"""Tự truy nguồn của con số: số nào không có trong dữ liệu, lời người dùng, kết quả công cụ, và cũng không tính ra được từ các số đó."""
import bisect, functools, html, re, zipfile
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
    chu = cat_dai(chu)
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
        if not v:               # "1,2,3.4.5" không phải một con số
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
    kq, chu = set(), cat_dai(chu)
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


def tinh_sai(chu):
    """Các phép tính viết rõ ra (20 ghế × 1.250.000 đ = 25.000.000 đ, 30% × 25 triệu = 7,5 triệu) mà code tính lại thấy sai."""
    so = r"(\d[\d.,]*)\s*(%|nghìn|ngàn|triệu|tr\b|tỷ|tỉ)?"
    kq, chu = [], cat_dai(chu).replace("**", "")
    for m in re.finditer(r"(?<![\d.,])" + so + r"[^\d=×x*+\n|)]{0,25}[×x*]\s*" + so + r"[^\d=×x*+/\-\n|]{0,25}=\s*" + so, chu):
        if re.search(r"[+\-−–/×x*:÷]\s*$", chu[max(0, m.start() - 3):m.start()]):       # chỉ là đoạn cuối của phép tính dài hơn
            continue
        try:
            a, b, c = ({v.scaleb(DON_VI.get(m[i + 1] or "", 0)) / (100 if m[i + 1] == "%" else 1) for v in gia_tri(m[i])} for i in (1, 3, 5))
        except InvalidOperation:
            continue
        lech = lambda z: Decimal(6).scaleb(DON_VI[m[6]] - 2) if m[6] in DON_VI else Decimal(1) if abs(z) >= 10000 else Decimal("0.006")
        if a and b and c and not any(abs(x * y - z) <= max(lech(z), abs(z) / 1000) for x in a for y in b for z in c):
            kq.append(" ".join(m[0].split()))
    return kq[:5]


def gan(ds, x, sai):
    """Trong dãy đã xếp thứ tự có số nào cách x không quá sai."""
    i = bisect.bisect_left(ds, x - sai)
    return i < len(ds) and ds[i] <= x + sai


def moi_phep(co):
    """Kết quả mọi phép tính giữa hai số, và tổng các số đứng liền nhau, xếp thứ tự. Tính một lần rồi tra, vì tệp có thể có hàng trăm số."""
    ds, ra = [float(x) for x in dict.fromkeys(co)][:90], []
    for d in range(len(ds)):
        ra += list(accumulate(ds[d:d + 40]))[1:]
    for a in ds:
        for b in ds:
            ra += (a * b, a + b, a - b, a * b / 100, a * (100 - b) / 100, a * (100 + b) / 100)
            if b:
                ra += (a / b, a / b * 100, abs(a - b) / b * 100)
    return sorted(ra)


def tinh_ra(tim, sai, phep):
    """Số cần tìm có phải kết quả một phép tính không."""
    if max(tim) < 1000 and not sai:         # "24 tháng", "30 ngày" phải có trong nguồn, không suy ra được
        return False
    return any(gan(phep, float(t), max(float(sai), 0.5 if abs(t) >= 1000 else 0.005) + 1e-9) for t in tim)


def soat_so(chu, kho, ty_le={}, so_luong=()):
    """(các số không rõ nguồn, {số: nguồn}). kho: {giá trị: nguồn}. so_luong: các số trong lời người dùng."""
    ds, biet, nguon = cac_so(chu), [*ty_le, *so_luong], {}
    # Đơn giá trong nguồn nhân số lượng người dùng đưa, có hoặc không cộng thuế, trừ chiết khấu
    he_so = [(n * (100 + dau * p)) / 100 for n in {Decimal(1), *sorted(so_luong)[:60]} if n > 0 for p, dau in {Decimal(0): 1, **dict(ty_le)}.items() if dau and p < 100]
    xep = sorted((float(x), x) for x in kho) if len(kho) < 5000 else []
    for ten, v, sai in ds:
        g = next((x for x in v if x in kho), None)
        if g is None and sai:
            g = next((xep[i][1] for t in v if (i := bisect.bisect_left(xep, (float(t - sai),))) < len(xep) and xep[i][0] <= float(t + sai)), None)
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
        phep = moi_phep(biet)
        ra = [d for d in con if tinh_ra(d[1], d[2], phep)]
        if not ra:
            break
        for ten, v, _ in ra:
            nguon[ten] = "tính từ các số khác"
            biet += list(v)
        con = [d for d in con if d not in ra]
    return list(dict.fromkeys(d[0] for d in con)), nguon


CHU_SO = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9, "mười": 10, "chục": 10, "tá": 12}


def tong_don(loi, cau, ty):
    """Các tổng tiền tính được từ đơn giá trong nguồn của đúng những món được nhắc tới, nhân số lượng người dùng nêu."""
    nhac = " " + " ".join(re.findall(r"\w+", khong_dau(loi + " " + cau).lower())) + " "
    gia = {}
    for p in tep_nguon():
        for d in chu_luu(p).splitlines()[:3000]:
            o = [x.strip() for x in d.split("|")] if "|" in d else re.split(r"[:,]", d)
            ten = next((t for x in o if len(t := " ".join(re.findall(r"\w+", khong_dau(x).lower()))) >= 4 and not t.replace(" ", "").isdigit() and f" {t} " in nhac), None)
            if ten:
                gia.setdefault(ten, set()).update(v for x in o for _, vs, _ in cac_so(x) for v in vs if v >= 1000)
                gia[ten].update(Decimal(x) for x in o if x.isdigit() and int(x) >= 1000)
    sl = {Decimal(1), *(v for v in moi_so(loi) if 0 < v <= 10000), *(Decimal(n) for t, n in CHU_SO.items() if re.search(rf"(?i)\b{t}\b", loi))}
    tong = {Decimal(0)}
    for ds in list(gia.values())[:6]:
        tong |= {a + n * g for a in tong for g in list(ds)[:6] for n in sl}
        if len(tong) > 20000:
            break
    tong.discard(Decimal(0))
    return {(t * (100 + dau * p) / 100).normalize() for t in tong for p, dau in {Decimal(0): 1, **ty}.items() if p < 100}


def cach_ngay(*chu):
    """Số ngày giữa các ngày được nhắc tới, kể cả hôm nay."""
    ds = {bay_gio().date()}
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](20\d\d))?\b", " ".join(chu)):
        try:
            ds.add(dt.date(int(m[3] or bay_gio().year), int(m[2]), int(m[1])))
        except ValueError:
            pass
    return {Decimal(abs((a - b).days) + them) for a in ds for b in ds for them in (0, 1)}


def doc_chu(p):
    """Chữ trong tệp kết quả, mỗi đoạn hoặc hàng bảng một dòng. None nếu không đọc được loại này."""
    return doc_dong(p) if p.suffix.lower() in (".md", ".txt", ".docx", ".pptx") else None


@functools.lru_cache(1)
def tep_nguon():
    """Tệp đọc được chữ mà người dùng đã duyệt: dữ liệu, luật, skill. Đọc bằng chu_luu."""
    ds = [p for n in cac_nut() for p in (n / "LUAT.md", *(n / "_skill").rglob("*"))] + tep_du_lieu()
    return [p for p in ds if p.is_file() and p.suffix.lower() in DOC_DUOC and p.stat().st_size < 20_000_000]


def lien_quan(chu, toi_da=60):
    """Các dòng dữ liệu có chữ trùng với lệnh sắp gửi, dòng trùng nhiều đứng trước. Để người soát có cái mà so."""
    tu = lambda t: {x for x in re.findall(r"[\w@.-]{3,}", t.lower())}
    can, ds = tu(chu), []
    for p in tep_nguon():
        if p.name in ("LUAT.md", "SKILL.md"):
            continue
        for i, d in enumerate(chu_luu(p)[:1_000_000].splitlines()[:5000]):
            if (n := len(can & tu(d))) or i == 0:             # dòng đầu thường là tên cột
                ds.append((n + (0.5 if i == 0 else 0), f"[{p.stem}] {' '.join(d.split())[:300]}"))
    return "\n".join(d for _, d in sorted(ds, key=lambda x: -x[0])[:toi_da])


def moi_luat():
    """Mọi luật của người dùng, để người soát đối chiếu."""
    return "\n".join(f"[{ten_day_du(n) if n != AGENT else 'Mọi việc'}] {x}" for n in cac_nut() for x in doc_luat(n)[2])


def doc_kho(cac_khoa):
    """Kho số của việc này: lời người dùng, kết quả công cụ, và mọi tệp người dùng đã duyệt."""
    kho, nho = {}, LOGS / "so" / "_du-lieu.json"
    cu, moi = doc_json(nho, {}), {}
    for p in tep_nguon():
        ten, moc = str(p.relative_to(AGENT)), p.stat().st_mtime_ns
        moi[ten] = cu[ten] if ten in cu and cu[ten][0] == moc else [moc, [str(v) for v in moi_so(chu_luu(p))]]
        for v in moi[ten][1]:
            kho.setdefault(Decimal(v), ten)
    if moi != cu:
        ghi_json(nho, moi)
    for k in filter(None, cac_khoa):
        for v, n in doc_json(LOGS / "so" / f"{k}.json", {}).get("kho", {}).items():
            kho.setdefault(Decimal(v), n)
    return kho


@functools.lru_cache(1)
def ty_le():
    """{tỷ lệ: dấu} trong tệp nguồn: thuế, phí thì cộng (1), giảm giá, chiết khấu thì trừ (-1), không rõ thì 0."""
    kq = {}
    for p in tep_nguon():
        chu = chu_luu(p)[:2_000_000].lower()
        for m in re.finditer(r"(?<![\d.,])(\d[\d.,]*)\s*%", chu):
            tu = re.findall(r"vat|thuế|phí|tăng|giảm|chiết khấu|khuyến mãi", re.split(r"[%\n]", chu[max(0, m.start() - 40):m.start()])[-1])
            for v in gia_tri(m[1]):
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
