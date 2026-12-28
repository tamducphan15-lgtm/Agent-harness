"""SessionStart, SessionEnd. Nạp lại trạng thái, tạo mục lục, lưu điểm khôi phục, cảnh báo. Không tự sửa nội dung."""
import collections, gzip, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *
from giu_cay import giu_cay, loi_bao, nhac
from sap_xep import goi_neu_can
import thu_luat, sao_luu


def luu_git(canh_bao):
    """Báo thay đổi không qua duyệt, rồi lưu một điểm khôi phục trong git trên máy này. Không đẩy đi đâu."""
    if git("rev-parse", "--git-dir").returncode:
        return canh_bao.append("chưa có git nên không có điểm khôi phục. Chạy lại bộ cài")
    doi = [d[3:].strip('"') for d in git("status", "--porcelain", "-uall").stdout.splitlines()]
    la = [p for p in doi if not p.startswith("cong-viec/")]
    if la:
        canh_bao.append("lớp canh bị đổi ngoài các lệnh của Tro ly: " + ", ".join(la[:10]))
    if doi:
        git("add", "-A")
        if (r := git("commit", "-qm", f"Lưu tự động {bay_gio():%Y-%m-%d}")).returncode:
            canh_bao.append("không lưu được git: " + (r.stderr or r.stdout).strip()[:200])


def nguong(cb, nay):
    n = len(doc_luat(AGENT)[2])
    if n > 30: cb.append(f"LUAT.md ở gốc có {n} luật, quá 30: AI dễ bỏ sót. Chuyển luật nào chỉ dùng cho một mảng việc xuống ngăn đó")
    cu = [p.name for p in CHO_DUYET.rglob("*") if p.is_file() and p.name != ".gitkeep" and time.time() - p.stat().st_mtime > 14 * 86400]
    if cu: cb.append(f"_cho-duyet/ có {len(cu)} mục quá 14 ngày")
    la = [str(p.relative_to(AGENT)) for h in cac_du_an() for p in h.rglob("*") if p.name.lower() in TEP_LUAT or p.name == ".claude"]
    if la: cb.append("tệp luật lạ trong dự án: " + ", ".join(la[:5]))
    if not sandbox_con_nguyen():
        cb.append("cong-viec/.claude/settings.local.json khác canh-giu/file-quyen.json. Chạy lại bộ cài")

    # Lỗi hoặc số lần gọi hôm qua gấp đôi mức thường của 7 ngày trước đó
    dem = {}
    for p in sorted(p for p in NHAT_KY.glob("*.jsonl") if p.stem < nay)[-8:]:
        c = collections.Counter()
        for d in open(p):
            x = json.loads(d)
            c["gọi"] += bool(x["cong_cu"]) and x["quyet"] != "hoi"
            c["lỗi"] += x["quyet"] == "chan" or x["su_kien"] == "PostToolUseFailure"
        dem[p.stem] = c
    *truoc, cuoi = dem.values() or [None]
    if len(truoc) >= 3:
        for k in ("gọi", "lỗi"):
            tb = sum(c[k] for c in truoc) / len(truoc)
            if cuoi[k] > 2 * max(tb, 5):
                cb.append(f"số lần {k} ngày {list(dem)[-1]} là {cuoi[k]}, gấp đôi mức thường ({tb:.0f})")


def hang_thang(cb, nay):
    qua = [p.stem for p in tep_du_lieu() if p.suffix == ".md" and (dau_tep(p).get("han-ra") or "9") < nay]
    if qua: cb.append("dữ liệu quá hạn rà: " + ", ".join(sorted(qua)[:10]))
    nk = [p for p in NHAT_KY.glob("*.jsonl") if p.stem < nay][-30:]
    if len(nk) >= 20:
        chu = "".join(p.read_text() for p in nk)
        thua = [m for m, *_ in bang_phep() if m.split(":")[-1] not in chu]
        if thua: cb.append("30 ngày không dùng: " + ", ".join(thua))


def hang_quy(cb):
    for p in NHAT_KY.glob("*.jsonl"):
        if time.time() - p.stat().st_mtime > 90 * 86400:
            with open(p, "rb") as a, gzip.open(f"{p}.gz", "wb") as b:
                shutil.copyfileobj(a, b)
            p.unlink()


def viec_dang_do(sid):
    """Lời nhờ của những phiên bị tắt ngang trong ba ngày qua, mỗi phiên chỉ báo một lần."""
    ra = []
    with khoa():
        for p in sorted((LOGS / "phien").glob("*.json"), key=lambda p: -p.stat().st_mtime)[:30]:
            k = doc_json(p, {})
            if p.stem != sid and k.get("dang_do") and da_tat(k) and time.time() - k.get("lan_cuoi", 0) < 3 * 86400 and len(ra) < 3:
                f = folder_du_an(k.get("du_an"))
                ra.append(f"{dt.datetime.fromtimestamp(k['luot']):%H:%M %d/%m}, đang nhờ: \"{' '.join(k['dang_do'].split())}\"" + (f". Dự án {k['du_an']}: {f.relative_to(AGENT)}/" if f else ". Chưa có tệp nào được lưu"))
                ghi_json(p, {**k, "dang_do": None})
    return ra


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid, nguon = d["session_id"], d.get("source")
    if d["hook_event_name"] == "SessionEnd":
        with khoa():
            ph = doc_phien(sid)
            ph["ket_thuc"] = True
            ghi_json(tep_phien(sid), ph)
            ghi_khong_duyet(sid)
        for p in (LOGS / "giu").glob("*"):
            if p.stem == sid or time.time() - p.stat().st_mtime > 2 * 86400:
                p.unlink(missing_ok=True)
        sao_luu.goi_nen()           # để bản hôm nay có cả việc vừa làm
        return

    lay = sao_luu.lam_not()
    cb = loi_bao(*giu_cay())            # trước mọi việc khác, để cây đã đúng
    with khoa():
        ph = doc_phien(sid)
        if nguon in ("compact", "clear"):       # nội dung skill đã đưa có thể đã rơi khỏi ngữ cảnh
            ph["da_nap"], ph["cay_da_dua"] = [], None
            ghi_json(tep_phien(sid), ph)
        if ph["du_an"] and folder_du_an(ph["du_an"]):
            ph = gan_phien(sid, ph["du_an"])
        else:
            ghi_json(tep_phien(sid), ph)
    ngu_canh = [f"Bây giờ là {bay_gio():%H:%M %Y-%m-%d}."] + ([nhac(cb)] if cb else [])
    if lay:
        cb.insert(0, lay)
        ngu_canh.append(f"Báo người dùng một câu: {lay}")
    if ph["du_an"] and folder_du_an(ph["du_an"]) and nguon in ("compact", "resume"):      # 1
        if ph["chi_doc"]:
            ngu_canh.append("Phiên khác đang giữ dự án này. Phiên này CHỈ ĐƯỢC ĐỌC.")
        ngu_canh.append(in_du_an(ph["du_an"]))

    elif nguon in ("startup", "clear"):          # để "làm tiếp việc hôm qua" là hiểu ngay
        dang = sorted((p for p in (h / "trang-thai.md" for h in cac_du_an()) if p.is_file() and dau_tep(p).get("trang-thai") != "xong"), key=lambda p: -p.stat().st_mtime)[:5]
        if dang:
            ngu_canh.append("Việc gần đây chưa ghi là xong (mở lại bằng _cong-cu/mo-du-an mo <mã>):\n" + "\n".join(
                f"- {dau_tep(p).get('ma')} [{ten_day_du(nut_cua(p))}] ({dt.datetime.fromtimestamp(p.stat().st_mtime):%d/%m %H:%M}): " +
                (m[1][:150] if (m := re.search(r"(?m)^Mục tiêu:\s*(.+)$", p.read_text(errors='replace'))) else p.parent.name) for p in dang))
        if do := viec_dang_do(sid):
            ngu_canh.append("Lần trước máy hoặc cửa sổ bị tắt ngang khi trợ lý chưa trả lời xong. Người dùng hỏi tới thì dựa vào đây, xem sổ việc đã gửi và tệp trong dự án trước khi làm nốt, đừng làm lại từ đầu, đừng hỏi lại điều đã có:\n" + "\n".join("- " + x for x in do))
        if ngoai := da_lam_ngoai(toi_da=8):
            ngu_canh.append("Đã làm ra bên ngoài gần đây, theo sổ của lớp canh (tra thêm: _cong-cu/da-lam \"<từ khoá>\"). Người dùng hỏi đã gửi chưa, gửi gì thì trả lời theo sổ này, đừng chỉ tìm trong hộp thư. Lời nhờ ở dòng sau có thể đã đổi hoặc huỷ việc ở dòng trước:\n" + "\n".join("- " + x for x in ngoai))
        else:
            ngu_canh.append("Sổ của lớp canh: trợ lý CHƯA TỪNG gửi thư, tạo lịch hay làm gì ra bên ngoài. Người dùng hỏi một việc đã gửi chưa thì trả lời thẳng là trợ lý chưa gửi.")

    nay = f"{bay_gio():%Y-%m-%d}"
    with khoa():
        moc = doc_json(LOGS / "bao-tri.json", {})
        moi = {"ngay": nay, "thang": nay[:7], "quy": f"{nay[:4]}Q{(int(nay[5:7]) + 2) // 3}", "model": d.get("model") or moc.get("model")}
        ghi_json(LOGS / "bao-tri.json", moi)
    tao_muc_luc()                                                                           # 3
    noi_skill()
    tep = AGENT / ".claude" / "settings.local.json"         # có ngăn mới thì thêm vào danh sách khoá ghi
    if sandbox_con_nguyen() and (x := json.loads(tep.read_text()))["sandbox"] != (moi_ := json.loads(file_quyen(GOC))["sandbox"]):
        tep.write_text(json.dumps({**x, "sandbox": moi_}, ensure_ascii=False, indent=2) + "\n")
    if moc.get("ngay") != nay:
        luu_git(cb)                                                                         # 2
        nguong(cb, nay)                                                                     # 4
        if moc.get("thang") != moi["thang"]: hang_thang(cb, nay)
        if moc and moc.get("quy") != moi["quy"]: hang_quy(cb)
    cho = sum(1 for p in CHO_DUYET.rglob("*") if p.is_file() and p.name != ".gitkeep") if CHO_DUYET.is_dir() else 0
    if cho and nguon == "startup":
        cb.append(f"có {cho} đề xuất chờ bạn duyệt: mở Tro ly, chọn số 2")
    goi_neu_can()           # thủ thư rà cây, chạy nền
    if nguon == "startup":
        sao_luu.goi_nen()
        thu_luat.goi_nen()
        if ly := sao_luu.nhac_sao_luu():
            cb.append(ly)
            ghi_json(sao_luu.MOC_SL, {**doc_json(sao_luu.MOC_SL, {}), "nhac": bay_gio().timestamp()})
        if (n := len(thu_luat.toi_han())) and moc.get("ngay") != nay and bay_gio().weekday() == 0 or n and moc.get("thang") != moi["thang"]:
            cb.append(f"{n} luật cần xem lại còn đúng không: mở Tro ly, chọn số 8")
        if (m := d.get("model")) and moc.get("model") not in (None, m):
            cb.append("Claude vừa đổi sang phiên bản khác. Nên thử xem nó còn theo các luật không: mở Tro ly, chọn số 8")
    if cu := [p.name for p in tep_tha() if time.time() - p.lstat().st_ctime > 86400]:
        cb.append(f"{len(cu)} tài liệu trong _tha-vao-day/ quá một ngày chưa xếp: {', '.join(cu[:3])}. Mở Tro ly, chọn số 6")
    if hong := khoa_hong(doc_tay(CANH / "luat-khoa").splitlines()):
        cb.append("dòng khoá viết sai mẫu nên KHÔNG CÓ TÁC DỤNG, sửa trong canh-giu/luat-khoa: " + "; ".join(hong[:5]))
    if hong := phep_hong():
        cb.append("dòng viết sai trong canh-giu/bang-phep-cua-toi nên công cụ ở dòng đó đang bị cấm: " + "; ".join(hong[:5]) + ". Mẫu đúng có 4 cột: `mã công cụ | R2 | tất cả | 20`")
    if HONG.is_dir() and (ds := [p for p in HONG.iterdir() if p.suffix == ".json"]):
        cb.append("tệp ghi nhớ bị hỏng, đã cất vào agent-logs/hong và làm lại từ đầu: " + ", ".join(sorted({p.name.split("-", 2)[-1] for p in ds})[:5]))
        for p in ds:
            p.rename(p.with_name(p.name + ".da-bao"))
    if not nhat_ky_ghi_duoc():
        cb.append("KHÔNG GHI ĐƯỢC NHẬT KÝ, việc R2 và R3 đang bị chặn")
    ra = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(ngu_canh)}}
    if cb:
        ra["systemMessage"] = "Cảnh báo harness:\n- " + "\n- ".join(cb)
    print(json.dumps(ra, ensure_ascii=False))


main()
