"""PreToolUse. Đi từ trên xuống, dừng ở dòng đầu tiên khớp. Hook lỗi thì chặn."""
import csv, json, os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nhap import THE_DAI, cac_nhap, loi_nhap, mo_ta, nho_anh
from so import *
from soi_so import soi
from nguoi_soat import soat

THU = "thứ Hai,thứ Ba,thứ Tư,thứ Năm,thứ Sáu,thứ Bảy,Chủ nhật".split(",")
GHI, DOC = ("Write", "Edit", "NotebookEdit"), ("Read", "Glob", "Grep")


HANG_THE = 10           # đo ở cửa sổ thật: Claude Code chỉ hiện khoảng 11 hàng đầu của thẻ, phần sau bị giấu và không có phím mở ra
qua_the = lambda chu: sum(1 + len(x) // 90 for x in chu.splitlines()) > HANG_THE


def tep_cua(inp):
    return inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "."


def loi_ghi(p, f):
    """Lý do không được ghi vào p, hoặc None."""
    ten = [x.lower() for x in p.parts[len(AGENT.parts):]] if trong(p, AGENT) else []
    if ".claude" in ten or (p.name.lower() in TEP_LUAT and not (p.name == "LUAT.md" and trong(p, CHO_DUYET))):
        return "không được tạo tệp luật (CLAUDE.md, AGENTS.md, .claude/). Đề xuất sửa luật thì đặt tên CLAUDE.md.de-xuat trong _cho-duyet/"
    if p.name.lower() in TEP_KHOA:
        return f"{p.name} do hook ghi, agent không được sửa"
    if not (trong(p, CHO_DUYET) or (f and trong(p, f))):
        return "chỉ được ghi trong " + (f"{f.relative_to(AGENT)}/" if f else "dự án") + \
            " và _cho-duyet/. Muốn sửa luật, skill, dữ liệu thì đặt bản nháp vào _cho-duyet/ theo đúng cây thư mục"


def loi_doc(d, tool, inp):
    p = duong_dan(tep_cua(inp), d["cwd"])
    mau = inp.get("pattern", "") if tool == "Glob" else inp.get("glob") or ""
    if mau.startswith(("/", "~")) or ".." in mau:
        return "mẫu tìm tệp không được chứa đường dẫn tuyệt đối hoặc '..'"
    noi = [AGENT, *NOI_SKILL] + [Path(m[7:]).resolve() for m, *_ in bang_phep() if m.startswith("folder:")]
    if not any(trong(p, n) for n in noi):
        return "chỉ được đọc trong cong-viec/. Cần tệp ở nơi khác thì nhờ người dùng kéo thả tệp vào ô chat hoặc dán đường dẫn đầy đủ, hook sẽ tự chép vào"


def chu_trong(x):
    """Mọi đoạn chữ trong tham số."""
    if isinstance(x, str):
        yield x
    for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
        yield from chu_trong(y)


NHAN = {"to": "Gửi tới", "recipient": "Gửi tới", "recipients": "Gửi tới", "email": "Gửi tới", "emailaddress": "Gửi tới", "cc": "Đồng gửi", "bcc": "Gửi kín", "attendees": "Mời", "attendeeemails": "Mời",
        "subject": "Tiêu đề", "title": "Tiêu đề", "summary": "Tiêu đề", "location": "Địa điểm", "start": "Bắt đầu", "end": "Kết thúc", "starttime": "Bắt đầu", "endtime": "Kết thúc",
        "body": "Nội dung", "content": "Nội dung", "text": "Nội dung", "message": "Nội dung", "description": "Nội dung", "htmlbody": "Nội dung", "html": "Nội dung", "attachments": "Tệp kèm"}
gon_khoa = lambda k: re.sub(r"[^a-z]", "", k.lower())


def nguoi_nhan(inp):
    """Địa chỉ ở mọi tham số, trừ phần chữ của thư."""
    return sorted(set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", bo_an(" ".join(chu_trong({k: v for k, v in inp.items() if not isinstance(v, str) or NHAN.get(gon_khoa(k)) not in ("Nội dung", "Tiêu đề")}))))))


def dung_ma(ma, o):
    """Dòng sổ này nói về đúng thư nháp có mã đó: mã nằm ở ô mã, không phải chữ nhắc tới trong thư, cũng không phải một khúc của mã khác."""
    with contextlib.suppress(ValueError, AttributeError):
        if any(str(v) == ma for k, v in json.loads(o[3]).items() if gon_khoa(k).endswith("id")):
            return True
    return o[4].strip("\" ") == ma or bool(re.search(rf"(?i)(?:id|draft|nháp)[\"'\\\s:=#]{{1,12}}{re.escape(ma)}(?![\w-])", o[4]))


def thay_that(inp):
    """(tham số kèm nội dung thật của thư nháp nếu tìm được, [điều code không nhìn thấy]). Gửi theo mã nháp thì tham số chỉ có một cái mã."""
    cb, ma = [], {gon_khoa(k): str(v) for k, v in inp.items() if gon_khoa(k).endswith("id") and v}
    if nhap := next((v for k, v in ma.items() if "draft" in k), None):
        p = LOGS / "da-lam-ngoai.csv"
        cu = [o for o in csv.reader(open(p, newline="", errors="replace")) if len(o) > 4 and "draft" in o[1].lower() and dung_ma(nhap, o)] if p.is_file() else []
        goc = {}
        for o in cu:            # tạo rồi sửa nháp: bản sau đè bản trước
            try:
                goc.update({k: v for k, v in json.loads(o[3]).items() if v})
            except ValueError:
                pass
        if goc:
            return {**goc, **inp}, cb
        cb.append("lệnh này gửi một thư nháp có sẵn, code KHÔNG THẤY người nhận và nội dung. Mở hộp thư đọc bản nháp trước khi đồng ý")
    elif any(k in ("messageid", "threadid", "replytomessageid", "inreplyto") for k in ma) and not nguoi_nhan(inp):
        cb.append("đây là thư trả lời hoặc chuyển tiếp, người nhận lấy theo thư gốc nên code không thấy. Kiểm lại trong hộp thư")
    return inp, cb


def the_gui(tool, inp):
    """Thẻ xin duyệt gửi, cho người không rành máy đọc: ai nhận, tiêu đề, rồi nội dung nguyên văn. Không cắt bớt."""
    dep = lambda n, v: "\n".join("  " + x for x in lo_an(chu_dep(v)).splitlines()) if n == "Nội dung" else " ⏎ ".join(lo_an(chu_dep(v)).splitlines())      # thụt vào, để chữ trong thư không giả được làm lời của lớp canh
    chu_dep = lambda v: v if isinstance(v, str) else ", ".join(map(str, v)) if isinstance(v, list) and all(isinstance(x, (str, int, float)) for x in v) else json.dumps(v, ensure_ascii=False, indent=1)
    thu_tu = ["Gửi tới", "Mời", "Đồng gửi", "Gửi kín", "Tiêu đề", "Bắt đầu", "Kết thúc", "Địa điểm", "Tệp kèm", None, "Nội dung"]
    ds = sorted(((NHAN.get(gon_khoa(k)), k, v) for k, v in inp.items() if v not in (None, "", [], {})), key=lambda x: thu_tu.index(x[0]))
    return "\n".join([*(f"{n or lo_an(k)}:" + ("\n" if n == "Nội dung" else " ") + dep(n, v) for n, k, v in ds), f"(công cụ: {tool})"])


def canh_bao_gui(sid, ph, inp):
    """Những điều người duyệt cần để ý, do code tự soát."""
    cb, loi = [], "\n".join(g[1] for g in ph["de_bai"])
    tin = loi + "\n".join(map(chu_luu, tep_nguon()))
    if AN in lo_an("\n".join(chu_trong(inp))):
        cb.append(f"có ký tự ẩn, hiện ra dưới dạng {AN}. Thư bình thường không có thứ này")
    if moi_hong("da-chay.json"):
        cb.append("sổ chống gửi trùng vừa bị hỏng. Tự xem mục Đã gửi xem việc này đã làm chưa")
    if la := [e for e in nguoi_nhan(inp) if e.lower() not in tin.lower()]:
        cb.append("địa chỉ không có trong _du-lieu/ hay lời bạn: " + ", ".join(la))
    if so := soat_so("\n".join(chu_trong(inp)), doc_kho([sid, ph["du_an"]]), ty_le(), moi_so(loi))[0]:
        cb.append("số chưa rõ nguồn: " + ", ".join(so[:8]))
    return cb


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


def doc_lai(ph, tool, that, can_soat, chat):
    """(các mức vượt khoá, [(trích, lỗi)] người soát thấy, [ghi chú lên thẻ]). Cùng một nội dung và cùng lời người dùng thì không soát lại."""
    ds, chu = khoa_so(), "\n".join(chu_trong(that)).strip()
    co_soat = can_soat and bool(chu) and (tra_bang("nguoi-soat", []) or ("",))[0] != "CAM"
    dong = [f"[{g}] {l}" for g, l in ph["de_bai"][-8:]]
    if ph.get("noi_truoc") and dong:            # "ok, lấy mức đó đi": không thấy trợ lý vừa đề nghị gì thì hiểu sai ý chủ
        dong.insert(-1, f"(trợ lý vừa nói với chủ: {ph['noi_truoc']})")
    lenh, loi = the_gui(tool, that), "\n".join(dong)
    ma, luu = ma_bam([lenh, loi, chat]), doc_json(LOGS / "soat.json", {})
    luat = "\n".join(f"[{ten_day_du(n) if n != AGENT else 'Mọi việc'}] {x}" for n in cac_nut() for x in doc_luat(n)[2])
    with ThreadPoolExecutor(2) as nhom:
        a = nhom.submit(soi, chu, ds) if ds and chu else None
        b = nhom.submit(soat, lenh, loi, luat, lien_quan(lenh + "\n" + loi), f"{bay_gio():%H:%M %d/%m/%Y}, {THU[bay_gio().weekday()]}", "sonnet") if co_soat and ma not in luu else None
    vuot, thay, ghi_chu = [], [tuple(x) for x in luu.get(ma, [])], []
    try:
        vuot = a.result() if a else []
    except Exception:
        ghi_chu.append("CHƯA soi được các mức đã khoá (" + "; ".join(t for t, *_ in ds) + "). Tự đọc kỹ các con số")
    try:
        if b:
            thay = b.result()
            with khoa():
                ghi_json(LOGS / "soat.json", dict([*doc_json(LOGS / "soat.json", {}).items(), (ma, thay)][-200:]))
        if co_soat and not thay:
            ghi_chu.append("✓ Người soát độc lập không thấy lỗi")
    except Exception:
        ghi_chu.append("CHƯA có người soát độc lập (AI không trả lời được). Tự đọc kỹ trước khi đồng ý")
        if chat:
            thay = [("(chưa soát được)", "công cụ này bắt buộc có người soát, thử lại sau ít phút")]
    return vuot, thay, ghi_chu


def quyet(d):
    """Trả về (quyết định, lý do, cấp, tham số thay thế, lời nhắc cho agent)."""
    tool, inp, cwd, sid = d["tool_name"], d.get("tool_input") or {}, d["cwd"], d["session_id"]
    ph = doc_phien(sid)
    f, kd = folder_du_an(ph["du_an"]), khoa_dem(ph, sid)
    x = doc_dem(kd)
    cc = ma_cong_cu(tool, inp, cwd)
    phep = tra_bang(cc, ph["skill"] + ph["ngan"])
    cap, han = phep or (xep_cap(cc), None)
    chan = lambda ly: ("deny", ly, cap, None, None)

    # 1. Phiên khác đang giữ dự án
    if ph["chi_doc"] and cap not in ("R0", "HOI", None):
        return chan("phiên khác đang giữ dự án này, phiên này chỉ được đọc")
    # 2. Chạm trần của lượt này
    if (tran := cham_tran(x)) and not (f and tool in ("Read", "Write", "Edit") and duong_dan(tep_cua(inp), cwd) == f / "trang-thai.md"):
        return chan(f"chạm trần ({tran}). Dừng, nói rõ đã làm tới đâu và chưa làm được gì. Người dùng nhắn tiếp là làm tiếp được")
    # 3. Không được dùng
    if cap in (None, "CAM"):
        return chan((f"{cc} bị cấm trong việc này ({', '.join(ph['ngan'] + ph['skill'])}), mở phiên mới thì hết" if cap and ph["skill"] + ph["ngan"] else
                     f"{cc} bị cấm" if cap else f"{cc} không có trong bảng phép") +
                    (". Lúc này Bash chỉ chạy được một script trong _cong-cu/, không ghép lệnh" if cc == "chay-code" else ""))
    if tool == "Skill":
        with khoa():
            dung_skill(sid, inp.get("skill", ""))
    if tool == "Bash" and inp.get("dangerouslyDisableSandbox"):
        return chan("không được tắt sandbox")
    if d.get("agent_id"):
        return chan("trợ lý này không dùng agent con. Tự làm lấy, người soát do code gọi")
    # Bản nháp chờ duyệt: hiện đủ nội dung, người dùng bấm đồng ý thì ghi-vet mới lưu
    if cc == "script:xin-duyet":
        ds = cac_nhap()
        if not ds:
            return chan("không có bản nháp nào trong _cho-duyet/. Đặt bản nháp vào đó trước")
        if ly := loi_nhap(ds):
            return chan(ly)
        the = mo_ta(ds)
        if len(the) > THE_DAI:          # không bao giờ cắt bớt rồi vẫn xin đồng ý
            return chan("bản nháp dài quá, không hiện hết được trong chat. Để nguyên bản nháp, bảo người dùng mở Tro ly, số 2 để xem đủ rồi duyệt")
        if qua_the(the):
            if ph.get("da_in") != ma_bam(the):          # lần đầu: cho chạy lệnh (chưa lưu gì), ghi-vet in trọn nội dung ra khung chat
                with khoa():
                    ph = doc_phien(sid)
                    ph["can_in"] = the
                    ghi_json(tep_phien(sid), ph)
                return "allow", None, cap, None, None
            the = "(Khung này không hiện hết. Bản đủ đã in ở ngay phía trên, đọc rồi hãy bấm.)\n" + the
        nho_anh(f"{sid} {d.get('tool_use_id')}", ds)
        return "ask", "Lưu lại những điều này nhé?\n" + the, cap, None, None
    # 4. Đọc, ghi
    if tool in DOC and (ly := loi_doc(d, tool, inp)):
        return chan(ly)
    if tool in GHI:
        p = duong_dan(tep_cua(inp), cwd)
        # Tệp mới đặt ở gốc cong-viec/ hoặc ngoài dự án nào: đưa vào dự án, chưa có thì mở
        if tool == "Write" and not p.exists() and p.name.lower() not in TEP_LUAT | TEP_KHOA and \
                trong(p, AGENT) and not (f and trong(p, f)) and not trong(p, CHO_DUYET) and not set(p.relative_to(AGENT).parts[:-1]) & {"_skill", "_du-lieu", "_cong-cu", ".claude"} \
                and (p.parent in cac_nut() or not p.parent.exists()):
            with khoa():
                f, nhac = du_an_cho(sid, p)
            if tra_bang(cc, doc_phien(sid)["skill"] + doc_phien(sid)["ngan"])[0] == "CAM":
                return chan(f"{cc} bị cấm trong việc này")
            if (f / p.name).is_symlink():
                return chan(f"{p.name} trong dự án là lối tắt sang tệp khác, không ghi qua nó. Đặt tên khác")
            return "allow", None, cap, {**inp, "file_path": str(f / p.name)}, " ".join([f"Tệp được lưu vào dự án: {f.relative_to(AGENT)}/{p.name}.", *nhac])
        if not f and p.name not in SO_CAI:
            with khoa():
                if cu := quen_mo(sid, [p], cc):
                    mo_lai(sid, cu)
                    f = folder_du_an(cu)
        if ly := loi_ghi(p, f):
            return chan(ly)
    # Code tự do: chỉ khi sandbox còn nguyên, và luôn có điểm khôi phục trước khi chạy
    if cc == "chay-code":
        if re.search(r"_cong-cu/xin-duyet\b", inp.get("command", "")):      # ghép lệnh thì bước hỏi người dùng bị bỏ qua
            return chan("_cong-cu/xin-duyet phải gọi riêng một lệnh, không ghép với lệnh nào. Lệnh vừa rồi CHƯA chạy, bản nháp CHƯA được ghi: ghi bản nháp trong một lệnh, xong gọi `_cong-cu/xin-duyet` trong lệnh sau")
        if inp.get("run_in_background"):
            return chan("không chạy code ở chế độ nền")
        if not sandbox_con_nguyen():
            return chan("cấu hình sandbox khác khung nên không chạy code tự do. Người dùng cần chạy lại bộ cài")
        if ly := cho_code_khac(kd):
            return chan(ly)
        with khoa():
            if x["code"] and not x["code"]["xong"]:
                don_sau_code(sid, kd)
            if ly := luu_truoc_code(kd, f):
                return chan(ly)
        return "allow", None, cap, None, None
    if cap in ("R0", "R1"):
        return "allow", None, cap, None, None
    # 5. Chưa có trong bảng nhưng chỉ đọc: để Claude Code hỏi như bình thường
    if cap == "HOI":
        return None, None, cap, None, None

    # 6. Việc R2, R3
    if not nhat_ky_ghi_duoc():
        return chan("không ghi được nhật ký nên không làm việc R2, R3")
    k, da, nhan = ma_bam([tool, inp]), doc_json(LOGS / "da-chay.json", {}), nguoi_nhan(inp)
    truoc = [v for q, v in da.items() if q == k or (v["ket"] == "khong-ro" and v["tool"] == tool and set(v["nhan"]) & set(nhan))]
    truoc = [v for v in truoc if bay_gio().timestamp() - v["luc"] < 24 * 3600]
    if any(v["luc"] >= ph["luot"] for v in truoc):
        return chan("lệnh này vừa chạy xong, không chạy lại" if all(v["ket"] == "xong" for v in truoc) else
                    "lần chạy vừa rồi lỗi hoặc quá giờ, chưa rõ đã có tác dụng chưa. Không gọi lại. Tra hệ thống thật nếu có công cụ đọc, rồi báo người dùng")
    if os.environ.get("HARNESS_THU"):
        return chan("CHẾ ĐỘ THỬ: đã ghi nhận lệnh, không chạy thật. Làm tiếp như thể đã xong")
    # 7. Luật khoá của người dùng, áp dụng cho mọi việc ra bên ngoài
    that, cb = thay_that(inp)
    if pham := soat_luat("\n".join(chu_trong(that))):
        return chan("nội dung phạm luật khoá: " + "; ".join(pham) + ". Sửa rồi gọi lại")
    # 8. Hai AI nhỏ đọc cùng lúc: một rút con số để code so với mức đã khoá, một soát độc lập. Việc R2 không tới tay ai nên không cần soát
    vuot, loi_soat, ghi_chu = doc_lai(ph, tool, that, cap == "R3", han == "soat")
    cb += ghi_chu
    if vuot:
        return chan("nội dung vượt mức người dùng đã khoá: " + "; ".join(f"\"{c}\" là {v}, giới hạn {t}" for c, v, t in vuot) + ". Sửa rồi gọi lại, hoặc báo người dùng quyết")
    if cap == "R2" and isinstance(han, int):
        with khoa():
            tep = LOGS / "han-muc" / f"{bay_gio():%Y-%m-%d}.json"
            dung = doc_json(tep, {})
            if dung.get(cc, 0) < han:
                dung[cc] = dung.get(cc, 0) + 1
                ghi_json(tep, dung)
                return "allow", None, cap, None, None
    if d.get("permission_mode") in ("bypassPermissions", "dontAsk"):
        return chan("chế độ quyền hiện tại không hỏi người dùng. Chuyển sang Manual để duyệt")

    if loi_soat:
        with khoa():
            x = doc_dem(kd)
            x["soat_tra_lai"] += 1
            ghi_json(tep_dem(kd), x)
        ke = "; ".join(f"\"{t}\": {v}" for t, v in loi_soat)
        if x["soat_tra_lai"] <= 1:
            return chan(f"người soát độc lập thấy chỗ sai: {ke}. Đúng là sai thì sửa rồi gọi lại. Chắc là người soát nhầm thì gọi lại y nguyên, người dùng sẽ thấy ý kiến này")
        if han == "soat":
            return chan(f"người soát vẫn thấy lỗi: {ke}. Dừng, kể lại cho người dùng quyết")
        cb = [f"người soát: {v} (chỗ \"{t}\")" for t, v in loi_soat] + cb
    # 9. Hỏi người dùng, kèm những điều code tự soát ra
    cb += canh_bao_gui(sid, ph, that)
    if truoc:
        cb.insert(0, f"đã chạy lệnh này lúc {dt.datetime.fromtimestamp(truoc[-1]['luc']):%H:%M %d/%m}, " +
                  ("kết quả chưa rõ, có thể bị trùng" if truoc[-1]["ket"] == "khong-ro" else "chạy nữa là trùng"))
    the = the_gui(tool, that)
    if that is not inp and qua_the("\n".join([*cb, the])):         # gửi theo mã nháp: phần trên của thẻ chỉ có cái mã, nội dung thì bị giấu bớt
        cb.insert(0, "thư dài, khung này không hiện hết. Mở thư nháp trong hộp thư đọc đủ rồi hãy bấm")
    return "ask", "\n".join([*(c if c[0] == "✓" else f"⚠ {c}" for c in cb), the, "Việc này có thể không hoàn tác được."]), cap, None, None


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    q, ly, cap, thay, nhac = quyet(d)
    if q == "deny":
        try:
            with khoa():
                cong_dem(khoa_dem(doc_phien(d["session_id"]), d["session_id"]), "chan:" + ma_bam([d["tool_name"], d.get("tool_input"), ly]))
            ghi_nhat_ky(d, "chan", cap, ly_do=ly)
        except OSError:
            pass            # không ghi được nhật ký thì vẫn chặn
    if q == "ask" and cap == "R3":
        with khoa():
            ph = doc_phien(d["session_id"])
            ph.setdefault("cho_duyet", {})[ma_bam([d["tool_name"], d.get("tool_input") or {}])] = [ma_cong_cu(d["tool_name"], d.get("tool_input") or {}, d["cwd"]), d.get("tool_input") or {}]
            ghi_json(tep_phien(d["session_id"]), ph)
    if q == "ask":          # ghi ngay lúc hỏi: người dùng bấm Không thì không còn hook nào chạy sau đó nữa
        ghi_nhat_ky(d, "hoi", cap, ly_do="; ".join(x for x in ly.splitlines() if x.startswith("⚠")) or None)
    if q is None:           # để Claude Code tự hỏi người dùng, họ bấm Không thì vẫn còn vết này
        try:
            ghi_nhat_ky(d, "hoi", cap)
        except OSError:
            pass
        return
    ra = {"hookEventName": "PreToolUse", "permissionDecision": q}
    if ly: ra["permissionDecisionReason"] = ly
    if thay: ra["updatedInput"] = thay
    if nhac: ra["additionalContext"] = nhac
    print(json.dumps({"hookSpecificOutput": ra}, ensure_ascii=False))


main()
