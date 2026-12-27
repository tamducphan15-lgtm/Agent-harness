"""Giữ cây khi người dùng lỡ tay đổi tên, kéo nhầm, xoá nhầm trong folder cong-viec/.
So cây với ảnh chụp lần trước (agent-logs/cay.json). Chỉ có một cách sửa đúng thì tự sửa rồi báo. Có thể là cố ý thì hỏi:
ghi vào _cho-duyet/chuyen-cay, người dùng trả lời ở lệnh duyet. Tệp mất thì lấy lại từ git trên máy này."""
import fcntl, hashlib, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *
from sap_xep import MAT, chuyen, doi_mat, doi_ten_ngan, gop

ANH = LOGS / "cay.json"
TEP_HOI = "chuyen-cay"
TU_SINH = {"muc-luc.md", "so-du-an.csv"}        # code tự viết lại, không tính
r = lambda p: p.relative_to(AGENT).as_posix()
la_hoc = lambda x: Path(x).name in TEN_GIU
la_ngan = lambda x: not any(k[0] in "_." for k in Path(x).parts) and Path(x).name not in ("LUAT.md", "CLAUDE.md")


def mot(p):
    st = p.stat()
    return [st.st_ino, "d", sorted(x for x in os.listdir(p) if x[0] != "." and x not in TU_SINH)[:30]] if p.is_dir() else [st.st_ino, "f", st.st_size]


def tep_cua(f):
    """Dự án và mọi tệp bên trong."""
    return [f, *(Path(g) / t for g, ds, tep in os.walk(f) for t in tep if t[0] != ".")]


def nhan_du_an(f):
    """Trợ lý vừa làm việc trong dự án f: những gì đổi ở đó là việc của trợ lý, không phải người dùng lỡ tay."""
    if f and (cu := doc_json(ANH, None)):
        x = r(f)
        ghi_json(ANH, {**{k: v for k, v in cu.items() if k != x and not k.startswith(x + "/")}, **{r(p): mot(p) for p in tep_cua(f) if p.exists() and not p.is_symlink()}})


def chup():
    """{đường: [số hiệu trên ổ đĩa, loại, cỡ tệp hoặc tên các thứ bên trong]}. Đổi tên hay kéo đi chỗ khác thì số hiệu vẫn giữ."""
    kq = {}

    def them(p):
        if not p.is_symlink() and p.exists():
            kq[r(p)] = mot(p)
    for n in cac_nut():
        for p in (n, n / "_du-lieu", n / "_skill", n / "_du-an", *((q for q in (n / "_skill").iterdir() if q.is_dir()) if (n / "_skill").is_dir() else ())):
            if p != AGENT:
                them(p)
    for p in [CONG_CU, CHO_DUYET, THA, *cac_du_an()]:
        them(p)
    for goc, ds, tep in os.walk(AGENT):         # mọi tệp, kể cả tệp đang nằm sai chỗ
        ds[:] = [d for d in ds if d[0] != "." and Path(goc) / d not in (CHO_DUYET, THA)]
        for t in tep:
            if t[0] != "." and t not in TU_SINH:
                them(Path(goc) / t)
    return kq


def giong(cu, p):
    """Thứ ở p đúng là thứ đã chụp, không phải số hiệu bị dùng lại cho thứ khác."""
    if p.is_symlink() or p.is_dir() != (cu[1] == "d"):
        return False
    return bool(set(cu[2]) & set(os.listdir(p))) or not cu[2] and not os.listdir(p) if cu[1] == "d" else p.stat().st_size == cu[2]


def bam_git(p):
    chu = p.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(chu) + chu).hexdigest()


class NoiO:
    """Mọi thứ trong cây theo số hiệu và theo tên, đọc ổ đĩa một lần."""
    def __init__(self):
        self.so, self.ten = {}, {}
        for goc, ds, tep in os.walk(AGENT):
            ds[:] = [d for d in ds if d not in (".claude", ".git")]
            for t in (*ds, *tep):
                p = Path(goc) / t
                if not p.is_symlink():
                    self.so.setdefault(p.stat().st_ino, p)
                    self.ten.setdefault(t, []).append(p)

    def tim(self, x, cu, anh_cu, bam):
        """Nơi thứ x đang nằm bây giờ, hoặc None nếu không còn trong cây. bam: mã nội dung của tệp x trong bản lưu.
        Tệp thì phải đúng nội dung, vì tệp khác có thể trùng tên, trùng cỡ, hoặc được cấp lại số hiệu cũ."""
        dung = lambda p: r(p) != x and giong(cu, p) and (cu[1] == "d" or (bam_git(p) == bam if bam else p.name == Path(x).name))
        p = self.so.get(cu[0])
        if p and dung(p):
            return p
        for p in self.ten.get(Path(x).name, ()):        # chép sang rồi xoá bản cũ
            if r(p) not in anh_cu and cu[2] and dung(p) and (cu[1] == "f" or set(cu[2]) <= set(os.listdir(p))):
                return p


def tra_ve(a, b):
    """Đưa a về đúng chỗ b. Trả về False nếu chỗ đó đã có thứ khác nội dung."""
    if a.is_dir():
        for t in TU_SINH:
            (a / t).unlink(missing_ok=True)
    if b.exists() and gop(a, b) is None:
        return False
    chuyen(a, b)
    return True


def khoi_phuc(tep, moc="HEAD"):
    """Lấy lại các tệp {chỗ cần đặt: chỗ nằm trong bản lưu}. Trả về số tệp đã lấy lại."""
    thieu = {a: b for a, b in tep.items() if not os.path.lexists(AGENT / a) and trong((AGENT / a).resolve(), AGENT)}
    ten = AGENT.name if not git("cat-file", "-e", f"{moc}:{AGENT.name}").returncode else "Agent"       # bản lưu trước khi folder đổi tên
    cung = [a for a, b in thieu.items() if a == b and ten == AGENT.name]
    for i in range(0, len(cung), 500):
        git("checkout", moc, "--", *(f":(literal)cong-viec/{a}" for a in cung[i:i + 500]))
    for a, b in thieu.items():
        if a not in cung:
            q = subprocess.run(["git", "-C", str(GOC), "show", f"{moc}:{ten}/{b}"], capture_output=True)
            if not q.returncode:
                (AGENT / a).parent.mkdir(parents=True, exist_ok=True)
                (AGENT / a).write_bytes(q.stdout)
    return sum((AGENT / a).is_file() for a in thieu)


def sua_du_an(cu):
    """Dự án bị đổi tên, để sai chỗ hoặc bị chép thành hai: đặt lại cho đúng, giữ tên người dùng gõ."""
    bao = []
    ma_cua = lambda p: (dau_tep(p / "trang-thai.md").get("ma") or "") if (p / "trang-thai.md").is_file() and not p.is_symlink() else ""

    # Một việc hay một hộc bị kéo nhầm chỗ, không phải dự án
    nho = {}

    def la_viec(p):
        if p not in nho:
            nho[p] = p.name in TEN_GIU or any((p / t).exists() for t in ("LUAT.md", *TEN_GIU))
        return nho[p]

    def ve(p, n, ma):
        ten = ten_folder(re.sub(r"^" + ma + r"\b", "", p.name)) or "viec"
        k = p.relative_to(n / "_du-an").parts if trong(p, n / "_du-an") else ()
        dich = n / "_du-an" / (Path(*k[:2]) if len(k) == 3 and re.fullmatch(r"\d{4}/\d\d", "/".join(k[:2])) else Path(f"{bay_gio():%Y/%m}")) / f"{ma}-{ten}"
        i = 2
        while dich.exists() and dich != p:
            dich, i = dich.with_name(f"{ma}-{ten}-{i}"), i + 1
        if dich != p:
            dich.parent.mkdir(parents=True, exist_ok=True)
            p.rename(dich)
        return dich
    for n in cac_nut():
        if n != AGENT and re.fullmatch(r"[A-Z]+-\d+", ma := ma_cua(n)) and not la_viec(n):         # dự án bị kéo ra ngoài, trông như một ngăn
            cho = nut_cua(n.parent)
            bao.append(f"đưa dự án {r(n)} về {r(ve(n, cho, ma))}")
        elif (n / "_du-an").is_dir():
            for p in [p for m in ("*", "*/*", "*/*/*") for p in (n / "_du-an").glob(m) if p.is_dir() and not p.name.isdigit() and not la_viec(p) and not any(la_viec(q) for q in p.parents if trong(q, n / "_du-an") and q != n / "_du-an")]:
                if re.fullmatch(r"[A-Z]+-\d+", ma := ma_cua(p)) and (not p.name.startswith(ma + "-") or not re.fullmatch(r"\d{4}/\d\d/[^/]+", p.relative_to(n / "_du-an").as_posix())):
                    bao.append(f"đặt lại dự án {p.name} thành {r(ve(p, n, ma))}")
    theo_ma = {}
    for p in cac_du_an():
        theo_ma.setdefault("-".join(p.name.split("-")[:2]), []).append(p)
    so = max([int(k.split("-")[1]) for k in theo_ma], default=0)
    for ma, ds in theo_ma.items():
        for p in sorted(ds, key=lambda p: (cu.get(r(p), [0])[0] != p.stat().st_ino, len(p.name)))[1:]:
            so += 1
            moi = f"DA-{so:04d}"
            t = p / "trang-thai.md"
            if t.is_file() and not t.is_symlink():
                ghi_tep(t, re.sub(r"(?m)^ma:.*$", f"ma: {moi}", t.read_text(errors="replace"), count=1))
            q = p.with_name(moi + p.name[len(ma):])
            p.rename(q)
            bao.append(f"bản chép của dự án {ma} được đánh mã mới {moi}")
    return bao


def giu_cay():
    """Trả về ([đã tự sửa], [cần người dùng quyết]). Gọi ngoài khoa(). Lỗi ở đây không được làm hỏng hook gọi nó."""
    try:
        return giu_cay_()
    except Exception as e:
        return [f"chưa soát được cấu trúc cây ({type(e).__name__}: {e})"], []


def giu_cay_():
    if not AGENT.is_dir():
        return [], []
    LOGS.mkdir(exist_ok=True)
    with open(LOGS / ".giu-cay", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        cu, nay = doc_json(ANH, None), chup()
        if cu is None or cu == nay:
            if cu is None:
                ghi_json(ANH, nay)
            return [], []
        cho_cu = {(k, a) for k, m in doc_json(MAT, {}).items() for a in m["tep"]}
        sua, hoi, goc_cua, o_dia = [], [], {}, [None]        # goc_cua: đường bây giờ -> đường trong bản lưu
        luu = {t.split("\t", 1)[1][len("cong-viec/"):]: t.split("\t")[0].split()[2] for t in git("ls-tree", "-r", "-z", "HEAD", "--", "cong-viec").stdout.split("\0") if t}
        moc = git("rev-parse", "HEAD").stdout.strip()
        bo = lambda x: [cu.pop(k) for k in list(cu) if k == x or k.startswith(x + "/")]

        def trong_luu(x):
            for k in sorted(goc_cua, key=len, reverse=True):
                if x == k or x.startswith(k + "/"):
                    return goc_cua[k] + x[len(k):]
            return x

        def tep_da_luu(x):
            for b in (trong_luu(x), x):
                if kq := {x + t[len(b):]: t for t in luu if t == b or t.startswith(b + "/")}:
                    return kq
            return {}

        def theo(x, y):
            goc_cua[y] = trong_luu(x)
            doi_mat(x, y)
            for k in list(cu):
                if k == x or k.startswith(x + "/"):
                    cu[y + k[len(x):]] = cu.pop(k)

        def xu_ly(x):
            """Xử lý một thứ không còn ở chỗ cũ. Trả về True nếu cây hoặc ảnh chụp đã đổi, cần xét lại từ đầu."""
            if x not in nay and (AGENT / x).exists() and giong(cu[x], AGENT / x):
                return cu.pop(x) and False      # vẫn nằm đó, chỉ là chưa đúng kiểu, bước sau sửa
            o_dia[0] = o_dia[0] or NoiO()
            q = o_dia[0].tim(x, cu[x], cu, luu.get(trong_luu(x)))
            if q is None and x in nay:
                return False                    # folder được tạo lại, đồ bên trong xét riêng
            goc, ten = AGENT / x, Path(x).name
            y = q and r(q)
            if q and (la_hoc(x) and q.parent == goc.parent or cu[x][1] == "f" and (ten in ("LUAT.md", "SKILL.md") or x == "CLAUDE.md" or x.startswith("_cong-cu/")) and goc.parent.is_dir()):
                if tra_ve(q, goc):
                    sua.append(f"{y} đã được trả về {x}")
                    return True                 # đồ bên trong xét tiếp, có thể có thứ đã bị xoá
                hoi.append(f"dua-ve | {y} | {x}")
                return theo(x, y) or True
            if q and la_hoc(x):
                hoi.append(f"dua-ve | {y} | {x}")
                return theo(x, y) or True
            if q and cu[x][1] == "d" and la_ngan(x):
                if la_ngan(y):
                    doi_ten_ngan(x, y)          # lệnh cấm đi theo ngay, không chờ người dùng trả lời
                hoi.append(f"{'ten-moi' if q.parent == goc.parent and la_ngan(y) else 'dua-ve'} | {y} | {x}")
                return theo(x, y) or True
            if q:                               # dữ liệu, skill, dự án được dời đi chỗ khác: để thủ thư xem
                return theo(x, y) or True
            tep, loai = tep_da_luu(x), cu[x][1]
            bo(x)
            if goc.parent.is_dir() and (ten in ("LUAT.md", "SKILL.md") or x == "CLAUDE.md" or x.split("/")[0] == "_cong-cu"):
                if khoi_phuc(tep):
                    sua.append(f"{x} bị mất, đã khôi phục")
                else:
                    sua.append(f"{x} bị mất và chưa có bản lưu, bạn cần viết lại")
                return True
            elif x in ("_cho-duyet", "_tha-vao-day"):
                goc.mkdir(exist_ok=True)
            elif tep:
                nhan = x.split("/_du-an/")[0] + "/_du-an" if "/_du-an/" in "/" + x else x if loai == "d" else r(goc.parent)
                mat = doc_json(MAT, {})
                m = mat.setdefault(nhan.lstrip("/"), {"tep": {}})
                m["tep"].update({a: [b, moc] for a, b in tep.items()})
                ghi_json(MAT, mat)
            elif loai == "f" or not la_hoc(x):
                sua.append(f"{x} đã bị xoá và chưa có bản lưu")
        for _ in range(200):
            for x in [x for x in sorted(cu, key=lambda x: (x.count("/"), x)) if x not in nay or cu[x][1] == "d" and cu[x][0] != nay[x][0]]:
                if x in cu and xu_ly(x):
                    nay, o_dia[0] = chup(), None
                    break
            else:
                break
        for x in ("_du-an", "_du-lieu"):
            (AGENT / x).mkdir(exist_ok=True)
        sua += sua_du_an(cu)
        mat = doc_json(MAT, {})
        cho = CHO_DUYET / TEP_HOI
        dong = [d for d in (cho.read_text().splitlines() if cho.is_file() else []) if not d.startswith("khoi-phuc")] + hoi + [f"khoi-phuc | {k}" for k in mat]
        if dong:
            CHO_DUYET.mkdir(exist_ok=True)
            ghi_tep(cho, "\n".join(dict.fromkeys(dong)) + "\n")
        nay = chup()
        if git("status", "--porcelain", "--", "cong-viec").stdout:        # lưu luôn theo tên bây giờ, để lần sau lỡ xoá còn lấy lại được
            git("add", "-A", "--", "cong-viec")
            git("commit", "-qm", "Lưu thay đổi trong cong-viec/", "--", "cong-viec")
        ghi_json(ANH, nay)
        return sua, [t for t in map(ta, dict.fromkeys(hoi + [f"khoi-phuc | {k}" for k, m in mat.items() if any((k, a) not in cho_cu for a in m["tep"])])) if t]       # chỉ chuyện mới


def ta(d):
    """Lời giải thích cho một câu hỏi, hoặc "" nếu câu hỏi không còn đúng."""
    o = [x.strip() for x in d.split("|")]
    sach_ = lambda x: x and not x.startswith("/") and not {"..", ".claude", ".git"} & set(Path(x).parts)
    if len(o) == 3 and o[0] in ("dua-ve", "ten-moi") and sach_(o[1]) and sach_(o[2]) and (AGENT / o[1]).is_dir() | (AGENT / o[1]).is_file() and trong((AGENT / o[1]).resolve(), AGENT) and trong((AGENT / o[2]).resolve(), AGENT):
        return f"{o[2]} vừa bị đổi tên thành {o[1]}" if o[0] == "ten-moi" else f"{o[2]} vừa bị chuyển sang {o[1]}"
    if len(o) == 2 and o[0] == "khoi-phuc" and (m := doc_json(MAT, {}).get(o[1])):
        thieu = [t for t in m["tep"] if not os.path.lexists(AGENT / t)]
        if thieu:
            return f"{len(thieu)} tệp trong {o[1]} đã bị xoá: " + ", ".join(Path(t).name for t in thieu[:5]) + ("..." if len(thieu) > 5 else "")
    return ""


def nhac(cay):
    return "Người dùng vừa lỡ tay đổi cấu trúc folder. Báo họ bằng một hai câu dễ hiểu ở đầu câu trả lời tới: " + ". ".join(cay)


def loi_bao(sua, hoi):
    return ([f"đã tự sửa cấu trúc cây: {'; '.join(sua[:5])}" + (f" và {len(sua) - 5} chỗ khác" if len(sua) > 5 else "")] if sua else []) + \
        ([f"cần bạn trả lời, mở Tro ly chọn số 2: {'; '.join(hoi[:4])}" + (f" và {len(hoi) - 4} chuyện khác" if len(hoi) > 4 else "")] if (hoi := [h for h in hoi if h]) else [])
