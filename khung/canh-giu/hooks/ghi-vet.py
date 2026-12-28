"""PostToolUse, PostToolUseFailure, UserPromptSubmit, SubagentStart, SubagentStop. Chạy hết các bước."""
import csv, io, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from so import *
from nhap import ap_dung
from giu_cay import giu_cay, loi_bao, nhac
from sap_xep import MOC, TEP_DX


def ket_luan(loi):
    dong = {re.sub(r"[*_`.\s]+", " ", khong_dau(s)).strip().upper() for s in (loi or "").splitlines()}
    return "DAT" if "DAT" in dong and "KHONG DAT" not in dong else "KHONG DAT"


def chu_ket_qua(kq):
    """Phần chữ trong kết quả công cụ. Bỏ ảnh và dữ liệu nhị phân."""
    if isinstance(kq, str):
        return kq
    if isinstance(kq, list):
        return "\n".join(chu_ket_qua(x) for x in kq)
    if isinstance(kq, dict):
        if kq.get("type") == "image" or "base64" in kq:
            return ""
        return "\n".join(chu_ket_qua(v) for k, v in kq.items() if k not in ("type", "filePath", "file_path", "originalFile", "structuredPatch"))
    return ""


def tep_trong_loi(loi):
    """Các tệp có thật mà người dùng nêu đường dẫn trong lời nhắn: kéo thả, dán đường dẫn, kiểu Windows, tên có dấu cách không cần ngoặc.
    Nêu một folder nhỏ thì lấy cả folder."""
    def that(s):
        s = s.replace("\\ ", " ")
        if m := re.match(r"([A-Za-z]):[\\/](.*)", s):
            s = f"/mnt/{m[1].lower()}/" + m[2].replace("\\", "/")
        p = Path(os.path.realpath(os.path.expanduser(s)))
        if any(x.startswith(".") for x in p.parts) or trong(p, GOC) or trong(GOC, p):
            return
        if p.is_file():
            return p if p.stat().st_size < 200_000_000 else None
        if p.is_dir() and len(p.parts) > 3:
            ds = [q for q, _ in zip((q for q in p.rglob("*") if q.is_file()), range(101))]
            if 0 < len(ds) <= 100 and sum(q.stat().st_size for q in ds) < 200_000_000 and not any(x.startswith(".") for q in ds for x in q.relative_to(p).parts):
                return p

    i = 0
    for m in re.finditer(r"(?:(?<=[\s\"'(:,])|^)(?:~/|/|[A-Za-z]:[\\/])", loi):
        if m.start() < i:
            continue
        dong = loi[m.start():m.start() + 400].split("\n")[0]
        # Thử từ dài tới ngắn, chỉ cắt ở chỗ có thể hết tên
        for k in sorted({len(dong), *(x for c in re.finditer(r"[\s\"',;:?!.)<>|]", dong) for x in (c.start(), c.end()))}, reverse=True):
            try:
                p = that(dong[:k].strip()) if k > 1 else None
            except OSError:
                p = None
            if p:
                yield p
                i = m.start() + k
                break


def loi_nguoi_dung(d, sid):
    """Lời mới của người dùng: mở lượt mới, ghi đề bài, chép tệp được nêu vào dự án."""
    loi, chep, cay = d["prompt"], [], loi_bao(*giu_cay())
    with khoa():
        ph = doc_phien(sid)
        dong = [f"{bay_gio():%Y-%m-%d %H:%M}", loi]
        ph.update(luot=bay_gio().timestamp(), da_nhac=False, lan_cuoi=bay_gio().timestamp(), de_bai=[*ph["de_bai"], dong][-30:])
        ghi_json(tep_phien(sid), ph)
        kd = khoa_dem(ph, sid)
        x = doc_dem(kd)
        x.update(goi=0, giay=0, loi={}, lan_cuoi=0, soat_tra_lai=0)
        ghi_json(tep_dem(kd), x)
        them_kho(sid, loi, "bạn nói")
        if m := re.match(r"/([\w-]+)", loi):         # người dùng tự gõ /ten-skill
            dung_skill(sid, m[1])
            ph = doc_phien(sid)
        f = folder_du_an(ph["du_an"])
        if f and not ph["chi_doc"]:
            ghi_so(ph["du_an"], f, "de-bai.md", f"## {dong[0]}\n{loi}\n\n")
        for p in dict.fromkeys(tep_trong_loi(loi)):
            f = f or mo_tu_dong(sid)
            dich = f / "ben-ngoai" / p.name
            if ph["chi_doc"] or p.name.lower() in TEP_LUAT or dich.is_symlink():
                continue
            shutil.copytree(p, dich, dirs_exist_ok=True, ignore=lambda g, ds: [x for x in ds if x.lower() in TEP_LUAT or os.path.islink(os.path.join(g, x))]) if p.is_dir() else shutil.copyfile(p, dich)
            chep.append(f"{p} -> {dich.relative_to(AGENT)}")
    ngu_canh = ["Tệp người dùng nêu đã được chép vào dự án, dùng bản chép này: " + "; ".join(chep)] if chep else []
    if chep:
        with khoa():
            ngu_canh += nhac_khai(sid)
    if cay:
        ngu_canh.append(nhac(cay))
    moc = doc_json(MOC, {})
    tha, so = moc.get("tha"), moc.get("so")
    if (tha or so) and not moc.get("da_bao") and (CHO_DUYET / TEP_DX).is_file():
        ghi_json(MOC, {**moc, "da_bao": True})
        ngu_canh.append("Làm xong việc người dùng nhờ rồi thì thêm đúng một câu ở cuối: có " + " và ".join(
            ([f"{tha} tài liệu mới thả chờ bạn xác nhận chỗ xếp"] if tha else []) + ([f"{so} đề xuất sắp xếp lại"] if so else [])) + ", mở Tro ly chọn số 2.")
    if ngu_canh:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "\n".join(ngu_canh)}}, ensure_ascii=False))


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sk, sid = d["hook_event_name"], d["session_id"]
    if sk == "UserPromptSubmit":
        return loi_nguoi_dung(d, sid)
    ph = doc_phien(sid)
    f = folder_du_an(ph["du_an"])

    if sk in ("SubagentStart", "SubagentStop"):
        if d.get("agent_type") != "nguoi-soat" or not f:
            return
        with khoa():
            tep = LOGS / "soat" / (re.sub(r"[^\w-]", "", d["agent_id"]) + ".json")
            if sk == "SubagentStart":
                ghi_json(tep, van_tay(f))
                return
            x, vt = doc_dem(ph["du_an"]), van_tay(f)
            kl = ket_luan(d.get("last_assistant_message"))
            if doc_json(tep, None) != vt:
                kl = "KHONG DAT"        # tệp bị đổi trong lúc soát
            x["soat"] = {"ket_luan": kl, "van_tay": vt, "luc": bay_gio().timestamp()}
            x["soat_tra_lai"] = 0 if kl == "DAT" else x["soat_tra_lai"] + 1
            ghi_json(tep_dem(ph["du_an"]), x)
        ghi_nhat_ky(d, kl, ket_qua=d.get("last_assistant_message"))
        return

    tool, inp = d["tool_name"], d.get("tool_input") or {}
    cc = ma_cong_cu(tool, inp, d["cwd"])
    cap = (tra_bang(cc, ph["skill"] + ph["ngan"]) or (xep_cap(cc),))[0]
    hong = sk == "PostToolUseFailure"
    kq = d.get("error", "") if hong else d.get("tool_response")
    ra = kq.get("stdout", "") if isinstance(kq, dict) and tool == "Bash" else kq if isinstance(kq, str) else ""
    loi = ra if hong or (tool == "Bash" and ra.startswith("LOI")) else None
    nhac = bao = None          # bao: câu do code nói thẳng với người dùng, vì code biết chắc việc đã xảy ra

    # Vừa chạy code tự do: dọn trước khi làm gì khác
    if cc == "chay-code":
        with khoa():
            don = don_sau_code(sid, khoa_dem(ph, sid))
        if don:
            nhac = "; ".join(don[:10]) + "."
    if cc == "script:xin-duyet" and not hong:
        nhac = ap_dung()
        if nhac.startswith("Đã có hiệu lực"):
            bao = "✓ Đã lưu, có hiệu lực từ bây giờ."
    # Mở dự án xong thì gắn phiên
    if tool == "Bash" and "mo-du-an" in inp.get("command", "") and (m := re.search(r"(?m)^OK ([A-Z]+-\d+)\n## Trạng thái", ra)) and folder_du_an(m[1]):
        with khoa():
            if mo_lai(sid, m[1])["chi_doc"]:
                nhac = "Phiên khác đang giữ dự án này. Phiên này CHỈ ĐƯỢC ĐỌC."
    if tool == "Bash" and "mo-du-an" in inp.get("command", "") and (m := re.search(r"(?m)^OK viec (\S+)$", ra)) and (n := AGENT if m[1] == "chung" else nut(m[1])):
        with khoa():
            ph, ds = doc_phien(sid), []
            ph["da_nhac_khai"] = ph["du_an"]
            doi_viec(ph, n, ds, khai=True)
            ghi_json(tep_phien(sid), ph)
        nhac = " ".join(ds) or None
    ph = doc_phien(sid)
    f = folder_du_an(ph["du_an"])

    with khoa():
        # Việc R2, R3 đã chạy: ghi sổ, và nhớ để không chạy trùng
        if cap in ("R2", "R3") or (cap == "HOI" and "draft" in cc.lower()):       # nháp cũng ghi, để lúc gửi theo mã còn biết trong đó có gì
            t = io.StringIO()
            csv.writer(t, lineterminator="\n").writerow(
                [bay_gio().isoformat(timespec="seconds"), cc, "KHONG RO" if loi is not None else "OK",
                 che(json.dumps(inp, ensure_ascii=False)), che(kq if isinstance(kq, str) else json.dumps(kq, ensure_ascii=False))[:500]])
            with open(LOGS / "da-lam-ngoai.csv", "a", newline="") as s:
                s.write(t.getvalue())
            if f:
                ghi_so(ph["du_an"], f, "da-lam-ngoai.csv", t.getvalue())
            da = doc_json(LOGS / "da-chay.json", {})
            da[ma_bam([tool, inp])] = {"ket": "khong-ro" if loi is not None else "xong", "luc": bay_gio().timestamp(), "tool": tool,
                                       "nhan": sorted(set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps(inp))))}
            ghi_json(LOGS / "da-chay.json", dict(list(da.items())[-500:]))
        # Kho số để kiem-xong tự truy nguồn
        if tool in ("Write", "Edit") or cc == "chay-code":
            ghi_tu_go(sid, inp.get("command") or inp.get("content") or inp.get("new_string") or "")
        if tool not in ("Write", "Edit"):
            them_kho(sid, chu_ket_qua(kq), {"Bash": "code chạy", "Read": "tệp " + os.path.basename(inp.get("file_path", ""))}.get(tool, tool) + f" lúc {bay_gio():%H:%M}")
        cong_dem(khoa_dem(ph, sid), cc + ":" + re.sub(r"\d+", "#", loi)[:200] if loi is not None else None)
        ph["lan_cuoi"] = bay_gio().timestamp()
        ghi_json(tep_phien(sid), ph)

    if cap == "R3" and loi is None and not re.match(r"(?i)\W*(error|lỗi|fail|timeout|unauthori|denied)", chu_ket_qua(kq).strip()):      # có dịch vụ trả lỗi mà vẫn báo thành công
        ai = ", ".join(sorted(set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps({k: v for k, v in inp.items() if k.lower() not in ("body", "content", "text", "html", "htmlbody")}, ensure_ascii=False)))))
        bao = f"✓ Đã chạy xong lúc {bay_gio():%H:%M}: {cc.split('__')[-1]}" + (f", tới {ai}" if ai else "") + "."
    if cap == "R3" and loi is not None:
        nhac = (nhac + " " if nhac else "") + "KHÔNG RÕ lệnh này đã đi hay chưa. Không gọi lại. Nói với người dùng là chưa chắc đã gửi, nhờ họ xem mục Đã gửi (hoặc nơi tương ứng) trước khi làm lại. Đừng nói chắc là chưa gửi được."
    ghi_nhat_ky(d, "cho", cap, ket_qua=kq, ly_do=nhac, duyet="người dùng" if cap in ("R3", "HOI") else "bảng phép")
    if nhac or bao:
        print(json.dumps({**({"hookSpecificOutput": {"hookEventName": sk, "additionalContext": nhac}} if nhac else {}), **({"systemMessage": bao} if bao else {})}, ensure_ascii=False))


main()
