"""Duyệt bản nháp ngay trong khung chat. Trợ lý gọi _cong-cu/xin-duyet, chan hiện nội dung và hỏi, người dùng bấm đồng ý thì ghi-vet
mới cho có hiệu lực. Chỉ đúng nội dung đã hiện: tệp đổi sau lúc hỏi thì không nhận. Chuyện cần chọn (nghi trùng, sắp lại cây) để ở số 2."""
import hashlib, json, subprocess, sys
from chung import *

ANH_NHAP = LOGS / "xin-duyet.json"


def cac_nhap():
    return sorted(p for p in CHO_DUYET.rglob("*") if p.is_file() and not p.is_symlink() and p.name != ".gitkeep" and not (p.parent == CHO_DUYET and p.name.startswith("chuyen"))) if CHO_DUYET.is_dir() else []


def nho_anh(ma, ds):
    """Nhớ đúng nội dung đã hiện trên thẻ này. Mỗi thẻ một ảnh: hai cửa sổ cùng xin duyệt thì bấm Có ở thẻ nào chỉ nhận nội dung thẻ đó."""
    with khoa():
        ghi_json(ANH_NHAP, dict([*doc_json(ANH_NHAP, {}).items(), (ma, dau(ds))][-20:]))


def dau(ds):
    return {p.relative_to(CHO_DUYET).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in ds}


THE_DAI = 6000


def loi_nhap(ds):
    """Vì sao chưa được đem hỏi người dùng, hoặc None."""
    if any("_cong-cu" in p.relative_to(CHO_DUYET).parts for p in ds):
        return "script trong _cong-cu/ là code chạy được, không duyệt trong chat. Để nguyên bản nháp, bảo người dùng mở Tro ly, số 2"
    for p in (p for p in ds if p.name in ("LUAT.md", "luat-khoa")):
        goc = CANH / "luat-khoa" if p.name == "luat-khoa" else AGENT / p.relative_to(CHO_DUYET)
        co = {d.strip().removeprefix("- ") for d in goc.read_text(errors="replace").splitlines()} if goc.is_file() else set()
        if la := [x for x in dong_bo(p.read_text(errors="replace")) if x not in co]:
            return f"không có luật nào đúng nguyên văn như dòng bo: {la[0][:200]}. Chép lại nguyên văn luật cũ, và đặt bản nháp đúng ngăn đang chứa luật đó"
    k = CHO_DUYET / "luat-khoa"
    dong = k.read_text(errors="replace").splitlines() if k in ds else []
    if hong := khoa_hong(dong):
        return ("dòng khoá sai mẫu: " + "; ".join(hong) + ". Đủ 4 cột: `cam | cụm chữ | - | lời nhắc`, `phai-co | cụm chữ | chỉ khi có chữ này | lời nhắc`, `toi-da | tên giới hạn | 8% | lời nhắc`, "
                "`toi-thieu | ...`. Cột ba của khoá số là một số kèm đơn vị %, đồng, nghìn, triệu, ngày hoặc tháng")
    if any(len(d.split("|")[1].split(" / ")) > 8 for d in dong if d.count("|") == 3):
        return "dòng khoá quá nhiều cụm chữ, người dùng không đọc nổi. Giữ tối đa 8 cụm. Giới hạn bằng số thì dùng `toi-da` hoặc `toi-thieu`, đừng liệt kê từng số"


def thu_khoa(dong):
    """Thử khoá theo chữ trên thư đã gửi và tệp đã làm: (số cái sẽ bị chặn, tổng số cái)."""
    tep = sorted((p for d in cac_du_an() for p in d.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".docx", ".md", ".txt") and p.name not in TEP_HE_THONG | {"nguon.md"}),
                 key=lambda p: -p.stat().st_mtime)[:40]
    ds = [x for x in [*da_lam_ngoai("", 40), *map(chu_luu, tep)] if x]
    return sum(bool(soat_luat(x, dong)) for x in ds), len(ds)


def mo_ta(ds):
    """Lời giải thích cho người dùng, không có từ kỹ thuật. Thứ gì sẽ có hiệu lực thì hiện đủ, không giấu."""
    ra = []
    for p in ds:
        o = p.relative_to(CHO_DUYET)
        den, n = AGENT / str(o).removesuffix(".de-xuat"), []
        for t in o.parts[:-1]:
            if t[0] == "_":
                break
            n.append(t)
        nha = AGENT.joinpath(*n)
        ten = ten_day_du(nha) if n and nha.is_dir() else "mọi việc" if not n else None
        chu = p.read_text(errors="replace") if str(o) == "luat-khoa" else chu_luu(p)
        if len(chu) != len(lo := lo_an(chu)):
            ra.append(f"⚠ {o.name} có ký tự ẩn, hiện ra dưới dạng {AN}")
            chu = lo
        if str(o) == "luat-khoa":
            ra += [f"GỠ KHOÁ, từ giờ code không chặn điều này nữa: {x}" for x in dong_bo(chu)]
            for o in (cot_khoa(d) for d in chu.splitlines() if d.strip() and not d.lstrip().startswith("#")):
                if han_so(o):
                    ra.append(f"KHOÁ BẰNG CODE: {' / '.join(han_so(o)[0])} {'tối đa' if o[0] == 'toi-da' else 'tối thiểu'} {o[2]}. Lý do: {o[3]}. AI đọc thư xem đang hứa mức bao nhiêu, code so với mức này, vượt thì không gửi được.")
                elif len(o) == 4 and o[0] in ("cam", "phai-co"):
                    cum = " hoặc ".join(f'"{c.strip()}"' for c in o[1].split(" / ") if c.strip())
                    ra.append(f"KHOÁ BẰNG CODE: {'không được có' if o[0] == 'cam' else 'phải có'} chữ {cum}" + (f", mỗi khi nhắc tới \"{o[2]}\"" if o[2] != "-" else "") + f". Lý do: {o[3]}. Thư phạm thì không gửi được, tệp phạm thì trợ lý phải sửa.")
            if any(d.strip() and not d.lstrip().startswith(("#", "bo ", "bo|")) for d in chu.splitlines()):
                ra.append("  Chỉ nên đồng ý nếu đây là điều KHÔNG BAO GIỜ được sai. Còn chỉ là thói quen thì bấm Không, trợ lý vẫn nhớ.")
            bi, tong = thu_khoa(chu.splitlines())
            if bi:
                ra.append(f"  ⚠ Thử trên {tong} thư và tệp đã làm thì {bi} cái phạm. Nếu những cái đó vốn đúng thì khoá này quá rộng, nên bấm Không.")
        elif p.name == "LUAT.md":
            luat = [d.strip()[2:] for d in chu.splitlines() if d.strip().startswith("- ")]
            if ten is None:
                goi = next((d[2:].strip() for d in chu.splitlines() if d.startswith("# ")), n[-1])
                ra.append(f"VIỆC MỚI, sẽ đặt tên là \"{goi}\". Muốn tên khác thì bấm Không rồi nói tên bạn muốn.")
                ten = goi
                ra += [f"  {d.strip()}" for d in chu.splitlines() if d.strip() and not d.startswith("# ") and not d.strip().startswith("- ") and not dong_bo(d)]      # cả tệp được lưu, nên hiện đủ
            ra += [f"BỎ LUẬT CŨ của {ten}: {x}" for x in dong_bo(chu)] + [f"NHỚ cho {ten}: {x}" for x in luat]
        elif p.name == "SKILL.md":
            m = re.search(r"(?m)^description:\s*(.+)$", chu)
            ra.append(f"CÁCH LÀM \"{p.parent.name}\" cho {ten or n[-1]}: {m[1] if m else ''}" + (" (thay bản đang dùng)" if den.exists() else "") + "\n  Toàn bộ nội dung:\n" + "\n".join("  " + d for d in re.sub(r"\A---\n.*?\n---\n", "", chu, flags=re.S).strip().splitlines()))
        elif "_du-lieu" in o.parts:
            ra.append(f"LƯU TÀI LIỆU {o.name} cho {ten or n[-1]}" + (", THAY bản đang dùng, bản cũ được cất" if den.exists() else "") + f"\n  {(g := ' '.join(chu.split()))[:400] or '⚠ code không đọc được chữ nào trong tệp này. Mở Tro ly, số 2 để xem trước khi lưu'}" + (f"... (còn {len(g) - 400} chữ cái nữa, muốn xem hết thì bấm Không rồi mở Tro ly, số 2)" if len(g) > 400 else ""))
        else:
            ra.append(f"THÊM TỆP {o}, nội dung:\n" + ("\n".join("  " + d for d in chu.splitlines()) or "  (code không đọc được tệp này, nên bấm Không rồi mở Tro ly, số 2 để xem)"))
    return "\n".join(ra)


def ap_dung(ma):
    """Người dùng vừa bấm đồng ý ở thẻ này. Trả về lời nhắn cho trợ lý."""
    with khoa():
        tat = doc_json(ANH_NHAP, {})
        anh = tat.pop(ma, {})
        ghi_json(ANH_NHAP, tat)
    nay = dau(cac_nhap())
    dung = [k for k, v in anh.items() if nay.get(k) == v]
    if not dung:
        return "Chưa có gì được lưu: bản nháp đã đổi sau lúc người dùng xem. Gọi lại xin-duyet."
    r = subprocess.run([sys.executable, "-B", str(CANH / "lenh" / "duyet"), "--chat", *dung], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    con = [k for k in dung if (CHO_DUYET / k).exists()]
    xong = [k for k in dung if k not in con]
    return (f"Đã có hiệu lực: {', '.join(xong)}. Nói ngắn gọn với người dùng là đã lưu. " if xong else "") + \
        (f"Còn cần người dùng chọn ở Tro ly số 2 (nghi trùng tài liệu đang có, hoặc chưa đúng mẫu): {', '.join(con)}. {r.stdout[-600:] if not xong else ''}" if con else "")
