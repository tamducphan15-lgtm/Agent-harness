"""SessionStart, SessionEnd. Nạp lại trạng thái, tạo mục lục, lưu điểm khôi phục, cảnh báo. Không tự sửa nội dung."""
import collections, gzip, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *


def luu_git(canh_bao):
    """Báo thay đổi không qua duyệt, rồi lưu một điểm khôi phục trong git trên máy này. Không đẩy đi đâu."""
    if git("rev-parse", "--git-dir").returncode:
        return canh_bao.append("chưa có git nên không có điểm khôi phục. Chạy lại bộ cài")
    doi = [d[3:].strip('"') for d in git("status", "--porcelain", "-uall").stdout.splitlines()]
    la = [p for p in doi if not p.startswith(("Agent/ho-so/", "Agent/cho-duyet/")) and p != "Agent/du-lieu/muc-luc.md"]
    if la:
        canh_bao.append("thay đổi không qua duyệt: " + ", ".join(la[:10]))
    if doi:
        git("add", "-A")
        if (r := git("commit", "-qm", f"Lưu tự động {bay_gio():%Y-%m-%d}")).returncode:
            canh_bao.append("không lưu được git: " + (r.stderr or r.stdout).strip()[:200])


def nguong(cb, nay):
    n = len((AGENT / "CLAUDE.md").read_text().splitlines())
    n += len((AGENT / "luat" / "cua-toi.md").read_text().splitlines()) if (AGENT / "luat" / "cua-toi.md").exists() else 0
    if n > 100: cb.append(f"luật {n} dòng, quá 100: AI dễ bỏ sót. Chuyển bớt thành skill hoặc luật khoá")
    n = sum(d.startswith("[") for d in (AGENT / "bai-hoc.md").read_text().splitlines())
    if n > 30: cb.append(f"bai-hoc.md {n} mục, quá 30: chuyển bớt thành luật hoặc skill")
    cu = [p.name for p in CHO_DUYET.rglob("*") if p.is_file() and p.name != ".gitkeep" and time.time() - p.stat().st_mtime > 14 * 86400]
    if cu: cb.append(f"cho-duyet/ có {len(cu)} mục quá 14 ngày")
    la = [str(p.relative_to(AGENT)) for p in HO_SO.rglob("*") if p.name.lower() in TEP_LUAT or p.name == ".claude"]
    if la: cb.append("tệp luật lạ trong hồ sơ: " + ", ".join(la[:5]))
    if not sandbox_con_nguyen():
        cb.append("Agent/.claude/settings.local.json khác canh-giu/file-quyen.json. Chạy lại bộ cài")

    # Lỗi hoặc số lần gọi hôm qua gấp đôi mức thường của 7 ngày trước đó
    dem = {}
    for p in sorted(p for p in NHAT_KY.glob("*.jsonl") if p.stem < nay)[-8:]:
        c = collections.Counter()
        for d in open(p):
            x = json.loads(d)
            c["gọi"] += 1
            c["lỗi"] += x["quyet"] == "chan" or x["su_kien"] == "PostToolUseFailure"
        dem[p.stem] = c
    *truoc, cuoi = dem.values() or [None]
    if len(truoc) >= 3:
        for k in ("gọi", "lỗi"):
            tb = sum(c[k] for c in truoc) / len(truoc)
            if cuoi[k] > 2 * max(tb, 5):
                cb.append(f"số lần {k} ngày {list(dem)[-1]} là {cuoi[k]}, gấp đôi mức thường ({tb:.0f})")


def hang_thang(cb, nay):
    qua = [p.stem for p in DU_LIEU.rglob("*.md") if (dau_tep(p).get("han-ra") or "9") < nay]
    if qua: cb.append("dữ liệu quá hạn rà: " + ", ".join(sorted(qua)[:10]))
    het = sum(1 for d in (AGENT / "bai-hoc.md").read_text().splitlines()
              if d.startswith("[") and (m := re.search(r"hạn (\d{4}-\d\d-\d\d)", d)) and m[1] < nay)
    if het: cb.append(f"{het} bài học hết hạn")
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
    cb.append(f"đầu quý: chép folder {GOC} sang ổ ngoài. Dữ liệu chỉ nằm trên máy này")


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
        return

    with khoa():
        ph = doc_phien(sid)
        if ph["ho_so"] and folder_ho_so(ph["ho_so"]):
            ph = gan_phien(sid, ph["ho_so"])
        else:
            ghi_json(tep_phien(sid), ph)
    ngu_canh = [f"Bây giờ là {bay_gio():%H:%M %Y-%m-%d}."]
    if bai := bai_hoc():
        ngu_canh.append("Bài học người dùng đã duyệt, làm theo:\n" + "\n".join(f"- {re.sub(r'^.[^]]*. *', '', d)}" for d in bai))
    if ph["ho_so"] and folder_ho_so(ph["ho_so"]) and nguon in ("compact", "resume"):      # 1
        if ph["chi_doc"]:
            ngu_canh.append("Phiên khác đang giữ hồ sơ này. Phiên này CHỈ ĐƯỢC ĐỌC.")
        ngu_canh.append(in_ho_so(ph["ho_so"]))

    elif nguon in ("startup", "clear") and HO_SO.is_dir():          # để "làm tiếp việc hôm qua" là hiểu ngay
        dang = sorted((p for p in HO_SO.glob("*/*/*/trang-thai.md") if dau_tep(p).get("trang-thai") != "xong"), key=lambda p: -p.stat().st_mtime)[:5]
        if dang:
            ngu_canh.append("Việc gần đây chưa ghi là xong (mở lại bằng cong-cu/mo-ho-so mo <mã>):\n" + "\n".join(
                f"- {dau_tep(p).get('ma')} ({dt.datetime.fromtimestamp(p.stat().st_mtime):%d/%m %H:%M}): " +
                (m[1][:150] if (m := re.search(r"(?m)^Mục tiêu:\s*(.+)$", p.read_text(errors='replace'))) else p.parent.name) for p in dang))

    cb, nay = [], f"{bay_gio():%Y-%m-%d}"
    with khoa():
        moc = doc_json(LOGS / "bao-tri.json", {})
        moi = {"ngay": nay, "thang": nay[:7], "quy": f"{nay[:4]}Q{(int(nay[5:7]) + 2) // 3}"}
        ghi_json(LOGS / "bao-tri.json", moi)
    tao_muc_luc()                                                                           # 3
    if moc.get("ngay") != nay:
        luu_git(cb)                                                                         # 2
        nguong(cb, nay)                                                                     # 4
        if moc.get("thang") != moi["thang"]: hang_thang(cb, nay)
        if moc and moc.get("quy") != moi["quy"]: hang_quy(cb)
    cho = sum(1 for p in CHO_DUYET.rglob("*") if p.is_file() and p.name != ".gitkeep") if CHO_DUYET.is_dir() else 0
    if cho and nguon == "startup":
        cb.append(f"có {cho} đề xuất chờ bạn duyệt: mở Tro ly, chọn số 2")
    if not nhat_ky_ghi_duoc():
        cb.append("KHÔNG GHI ĐƯỢC NHẬT KÝ, việc R2 và R3 đang bị chặn")
    ra = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(ngu_canh)}}
    if cb:
        ra["systemMessage"] = "Cảnh báo harness:\n- " + "\n- ".join(cb)
    print(json.dumps(ra, ensure_ascii=False))


main()
