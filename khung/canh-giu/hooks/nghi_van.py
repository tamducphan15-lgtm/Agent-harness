"""Tìm tài liệu nghi trùng nội dung hoặc nghi lỗi thời để hỏi người dùng. Chỉ nghi là hỏi, không tự cất tệp nào.
Trùng: cùng nội dung, hoặc câu chữ giống phần lớn dù số khác nhau (bảng giá năm nay và năm ngoái), hoặc trùng tên gốc.
Lỗi thời: ghi hạn đã qua, hoặc chỉ nhắc tới năm cũ. Điều người dùng đã trả lời thì nhớ theo nội dung tệp, không hỏi lại."""
import datetime as dt, hashlib, html, os, re, subprocess, sys, zipfile, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *

GIU, VAN_BAN = LOGS / "giu.json", LOGS / "van-ban.json"
NGUONG = 0.6                    # giống từ 60% câu chữ thì hỏi
CHU_PHU = {"moi", "cu", "copy", "ban", "final", "v", "sua", "new", "old", "chinh", "thuc", "nhap", "cap", "nhat"}


def doc_chu(p, n=20000):
    """Chữ trong tệp Word, Excel, PowerPoint, PDF, văn bản. Không đọc được thì rỗng."""
    try:
        duoi = p.suffix.lower()
        if duoi in (".md", ".txt", ".csv"):
            with open(p, errors="replace") as f:
                s = f.read(n * 2)
        elif duoi in (".docx", ".xlsx", ".pptx") and p.stat().st_size < 20_000_000:
            with zipfile.ZipFile(p) as z:
                ten = [i for i in z.namelist() if re.fullmatch(r"word/document\.xml|xl/sharedStrings\.xml|xl/worksheets/sheet\d\.xml|ppt/slides/slide\d+\.xml", i)]
                s = " ".join(html.unescape(re.sub(r"<[^>]*>?", " ", z.open(i).read(n * 10).decode("utf-8", "replace"))) for i in ten[:20])
        elif duoi == ".pdf" and (py := GOC / "thu-vien" / "bin" / "python").exists():
            s = subprocess.run([str(py), "-I", "-c", "import sys,pypdf; print(' '.join(t.extract_text() for t in pypdf.PdfReader(sys.argv[1]).pages[:15]))", str(p)],
                               capture_output=True, text=True, timeout=15).stdout
        else:
            return ""
    except (subprocess.TimeoutExpired, OSError, zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError):
        return ""
    return " ".join(s.split())[:n]


def ten_goc(p):
    """Tên tệp bỏ số và các chữ như mới, cũ, copy: 'Bảng giá mới (2).xlsx' và 'bang-gia-2026.xlsx' là một."""
    return " ".join(t for t in re.findall(r"[a-z]+", khong_dau(p.stem).lower()) if t not in CHU_PHU)


def dau_van(ds):
    """{tệp: dấu nội dung}. Tệp chưa đổi thì lấy lại kết quả cũ."""
    cu, moi, kq = doc_json(VAN_BAN, {}), {}, {}
    for p in ds:
        st, k = p.stat(), str(p)
        x = cu.get(k)
        if not x or x["moc"] != [st.st_size, st.st_mtime_ns]:
            chu = doc_chu(p)
            tu = [re.sub(r"\d+", "0", t) for t in re.findall(r"\w+", chu.lower())]
            x = {"moc": [st.st_size, st.st_mtime_ns], "bam": hashlib.sha256(p.read_bytes()).hexdigest()[:20], "chu": ma_bam(chu.lower()) if len(tu) > 2 else "", "dau": chu[:400], "han": het_han(chu),
                 "cum": sorted({zlib.crc32(" ".join(tu[i:i + 3]).encode()) for i in range(len(tu) - 2)})[:400] if len(tu) >= 8 else []}
        kq[p] = moi[k] = x
    if moi != cu:
        ghi_json(VAN_BAN, {**{k: v for k, v in cu.items() if os.path.exists(k)}, **moi})
    return kq


def do_giong(p, a, q, b):
    """Mức giống nhau 0 đến 100."""
    if a["bam"] == b["bam"] or a["chu"] and a["chu"] == b["chu"]:
        return 100
    x, y = set(a["cum"]), set(b["cum"])
    if x and y:
        chung_ = sorted(x | y)[:400]
        g = len(x & y & set(chung_)) / len(chung_)
    else:
        g = 0
    if g >= NGUONG:
        return min(99, round(g * 100))
    ten = ten_goc(p)
    if len(ten.split()) >= 2 and ten == ten_goc(q) and p.suffix.lower() == q.suffix.lower() and (g >= 0.25 or not (x and y)):
        return max(50, round(g * 100))
    return 0


def da_giu(*bam):
    return " ".join(sorted(bam)) in set(doc_json(GIU, {}).get("cap", []))


def giu_lai(ds):
    """Người dùng bảo giữ hết các tệp này: nhớ từng cặp. Từ ba tệp trở lên là một bộ, ví dụ báo cáo từng tháng, tệp sau thuộc bộ thì không hỏi nữa."""
    bam = sorted(x["bam"] for x in dau_van([p for p in ds if p.is_file()]).values())       # giữ cả mã lặp, vì hai tệp có thể y hệt nhau
    g = doc_json(GIU, {})
    g["cap"] = sorted({*g.get("cap", []), *(f"{a} {b}" for i, a in enumerate(bam) for b in bam[i + 1:])})
    if len(set(bam)) >= 3:
        g["bo"] = [*g.get("bo", []), sorted(set(bam))][-100:]
    ghi_json(GIU, g)


def van_dung(p):
    """Tệp có vẻ cũ nhưng người dùng bảo vẫn dùng: một năm sau mới hỏi lại."""
    g = doc_json(GIU, {})
    g.setdefault("cu", {})[dau_van([p])[p]["bam"]] = f"{bay_gio():%Y-%m-%d}"
    ghi_json(GIU, g)


def con_hoi_cu(bam):
    n = doc_json(GIU, {}).get("cu", {}).get(bam)
    return not n or (bay_gio().date() - dt.date.fromisoformat(n)).days > 365


def cac_tep():
    return [p for p in tep_du_lieu() if not trong(p, THA) and p.stat().st_size]


def giong_voi(p):
    """Các tệp dữ liệu đang có mà tệp p nghi trùng: [(tệp, mức giống)], giống nhất trước."""
    d = dau_van([*cac_tep(), p])
    ds = [(q, do_giong(p, d[p], q, x)) for q, x in d.items() if q != p and not da_giu(d[p]["bam"], x["bam"])]
    trong_bo = [set(b) for b in doc_json(GIU, {}).get("bo", [])]
    ds = [(q, g) for q, g in ds if g and not (g < 100 and any(d[q]["bam"] in b and sum(d[t]["bam"] in b for t, _ in ds) >= 2 for b in trong_bo))]
    return sorted(ds, key=lambda x: -x[1])[:5]


def nhom_trung():
    """Các nhóm tệp nghi trùng trong cây: [([tệp], mức giống)]."""
    d, theo_cum, cap = dau_van(cac_tep()), {}, set()
    for p, x in d.items():
        for k in (x["bam"], x["chu"], "ten " + ten_goc(p) if len(ten_goc(p).split()) >= 2 else "", *x["cum"]):
            if k:
                theo_cum.setdefault(k, []).append(p)
    dem = {}
    for ds in theo_cum.values():
        if 1 < len(ds) <= 60:
            for i, a in enumerate(ds):
                for b in ds[i + 1:]:
                    dem[a, b] = dem.get((a, b), 0) + (1 if isinstance(k, int) else 1000)       # trùng mã hay trùng tên thì chắc chắn xét
    dem = [(a, b) for (a, b), n in dem.items() if n >= 0.3 * max(len(d[a]["cum"]), len(d[b]["cum"]))]
    canh = {(a, b): g for a, b in dem if not da_giu(d[a]["bam"], d[b]["bam"]) and (g := do_giong(a, d[a], b, d[b])) and not (a.name == b.name and d[a]["bam"] == d[b]["bam"])}
    for bo in (set(b) for b in doc_json(GIU, {}).get("bo", [])):
        ngoai = {}
        for a, b in canh:
            for x, y in ((a, b), (b, a)):
                if d[y]["bam"] in bo and d[x]["bam"] not in bo:
                    ngoai[x] = ngoai.get(x, 0) + 1
        canh = {(a, b): g for (a, b), g in canh.items() if g == 100 or not (ngoai.get(a, 0) >= 2 and d[b]["bam"] in bo or ngoai.get(b, 0) >= 2 and d[a]["bam"] in bo)}
    nhom = {}
    for (a, b), g in canh.items():
        x, y = nhom.get(a, [{a}, 100]), nhom.get(b, [{b}, 100])
        z = [x[0] | y[0], min(x[1], y[1], g)]
        for p in z[0]:
            nhom[p] = z
    ra = []
    for z in nhom.values():
        if z not in ra:
            ra.append(z)
    return [(sorted(s), g) for s, g in ra]


def het_han(chu):
    """Ngày hết hiệu lực ghi trong tệp, dạng yyyy-mm-dd, hoặc rỗng."""
    ra = []
    for m in re.finditer(r"(?i)(?:hiệu lực|áp dụng|hết hạn|có giá trị|hạn)[^.\d]{0,40}?(?:đến|tới|hết|ngày|:)[^\d.]{0,15}(\d{1,2})[/-](\d{1,2})[/-](20\d\d)", chu):
        if re.search(r"(?i)\btừ\b(?!.*\b(?:đến|tới|hết)\b)", m[0]):         # "áp dụng từ ngày" là lúc bắt đầu
            continue
        try:
            ra.append(dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat())
        except ValueError:
            pass
    return max(ra, default="")


def nghi_cu():
    """{tệp: lý do} các tệp nghi đã lỗi thời."""
    nay, ra = bay_gio().date(), {}
    for p, x in dau_van(cac_tep()).items():
        nam = [int(n) for n in re.findall(r"(?<!\d)(20[0-3]\d)(?!\d)", f"{p.stem} {x['dau']}")]
        ly = f"ghi hiệu lực đến {dt.date.fromisoformat(x['han']):%d/%m/%Y}, đã qua" if x["han"] and x["han"] < nay.isoformat() else f"chỉ nhắc tới năm {max(nam)}" if nam and max(nam) < nay.year else ""
        if ly and con_hoi_cu(x["bam"]):
            ra[p] = ly
    return ra
