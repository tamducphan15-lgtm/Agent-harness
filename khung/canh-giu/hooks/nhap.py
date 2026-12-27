"""Duyệt bản nháp ngay trong khung chat. Trợ lý gọi _cong-cu/xin-duyet, chan hiện nội dung và hỏi, người dùng bấm đồng ý thì ghi-vet
mới cho có hiệu lực. Chỉ đúng nội dung đã hiện: tệp đổi sau lúc hỏi thì không nhận. Chuyện cần chọn (nghi trùng, sắp lại cây) để ở số 2."""
import hashlib, json, subprocess, sys
from chung import *
from nhac_lai import thu_khoa

ANH_NHAP, XONG = LOGS / "xin-duyet.json", LOGS / "xin-duyet-xong.json"


def cac_nhap():
    return sorted(p for p in CHO_DUYET.rglob("*") if p.is_file() and not p.is_symlink() and p.name != ".gitkeep" and not (p.parent == CHO_DUYET and p.name.startswith("chuyen"))) if CHO_DUYET.is_dir() else []


def dau(ds):
    return {p.relative_to(CHO_DUYET).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in ds}


def mo_ta(ds):
    """Lời giải thích cho người dùng, không có từ kỹ thuật."""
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
        if str(o) == "luat-khoa":
            for o in ([x.strip().strip('"') for x in d.split("|")] for d in chu.splitlines() if d.strip() and not d.lstrip().startswith("#")):
                if han_so(o):
                    ra.append(f"KHOÁ BẰNG CODE: {' / '.join(han_so(o)[0])} {'tối đa' if o[0] == 'toi-da' else 'tối thiểu'} {o[2]}. Lý do: {o[3]}. Vượt mức rõ ràng thì không gửi được, câu nào code không chắc thì hiện ra cho bạn đọc lúc duyệt gửi.")
                elif len(o) == 4 and o[0] in ("cam", "phai-co"):
                    cum = " hoặc ".join(f'"{c.strip()}"' for c in o[1].split(" / ") if c.strip())
                    ra.append(f"KHOÁ BẰNG CODE: {'không được có' if o[0] == 'cam' else 'phải có'} chữ {cum}" + (f", mỗi khi nhắc tới \"{o[2]}\"" if o[2] != "-" else "") + f". Lý do: {o[3]}. Thư phạm thì không gửi được, tệp phạm thì trợ lý phải sửa.")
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
            tren = [y for m in duong_len(nha)[:-1] for y in doc_luat(m)[2]] if n else []
            ra += [f"NHỚ cho {ten}: {x}" + (f"\n  ⚠ Nới hơn luật đang có \"{t}\" nên trợ lý vẫn theo luật đó" if (t := luat_noi(tren, x)) else "") for x in luat]
        elif p.name == "SKILL.md":
            m = re.search(r"(?m)^description:\s*(.+)$", chu)
            ra.append(f"CÁCH LÀM \"{p.parent.name}\" cho {ten or n[-1]}: {m[1][:200] if m else ''}" + (" (thay bản đang dùng)" if den.exists() else ""))
        elif "_du-lieu" in o.parts:
            ra.append(f"LƯU TÀI LIỆU {o.name} cho {ten or n[-1]}" + (", THAY bản đang dùng, bản cũ được cất" if den.exists() else "") + f"\n  {' '.join(chu.split())[:160]}")
        else:
            ra.append(f"THÊM TỆP {o}")
    return "\n".join(ra)[:3000]


def ap_dung():
    """Người dùng vừa bấm đồng ý. Trả về lời nhắn cho trợ lý."""
    anh = doc_json(ANH_NHAP, {})
    ANH_NHAP.unlink(missing_ok=True)
    nay = dau(cac_nhap())
    dung = [k for k, v in anh.items() if nay.get(k) == v]
    if not dung:
        return "Chưa có gì được lưu: bản nháp đã đổi sau lúc người dùng xem. Gọi lại xin-duyet."
    r = subprocess.run([sys.executable, "-B", str(CANH / "lenh" / "duyet"), "--chat", *dung], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    con = [k for k in dung if (CHO_DUYET / k).exists()]
    xong = [k for k in dung if k not in con]
    if xong:
        ghi_json(XONG, {"luc": bay_gio().timestamp(), "tep": xong})
    return (f"Đã có hiệu lực: {', '.join(xong)}. Nói ngắn gọn với người dùng là đã lưu. " if xong else "") + \
        (f"Còn cần người dùng chọn ở Tro ly số 2 (nghi trùng tài liệu đang có, hoặc chưa đúng mẫu): {', '.join(con)}. {r.stdout[-600:] if not xong else ''}" if con else "")
