"""PostToolUse, PostToolUseFailure, UserPromptSubmit, SubagentStart, SubagentStop. Chạy hết các bước."""
import csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chung import *


def them_de_bai(ma, f, ds):
    ghi_so(ma, f, "de-bai.md", "".join(f"## {gio}\n{loi}\n\n" for gio, loi in ds))


def ket_luan(loi):
    dong = {re.sub(r"[*_`.\s]+", " ", khong_dau(s)).strip().upper() for s in (loi or "").splitlines()}
    return "DAT" if "DAT" in dong and "KHONG DAT" not in dong else "KHONG DAT"


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sk, sid = d["hook_event_name"], d["session_id"]

    if sk == "UserPromptSubmit":
        with khoa():
            ph, dong = doc_phien(sid), [f"{bay_gio():%Y-%m-%d %H:%M}", d["prompt"]]
            if f := folder_ho_so(ph["ho_so"]):
                if not ph["chi_doc"]:
                    them_de_bai(ph["ho_so"], f, [dong])
            else:
                ph["de_bai"].append(dong)
                ghi_json(tep_phien(sid), ph)
        return

    ph = doc_phien(sid)
    f = folder_ho_so(ph["ho_so"])

    if sk in ("SubagentStart", "SubagentStop"):
        if d.get("agent_type") != "nguoi-soat" or not f:
            return
        with khoa():
            tep = LOGS / "soat" / (re.sub(r"[^\w-]", "", d["agent_id"]) + ".json")
            if sk == "SubagentStart":
                ghi_json(tep, van_tay(f))
                return
            x, vt = doc_dem(ph["ho_so"]), van_tay(f)
            kl = ket_luan(d.get("last_assistant_message"))
            if doc_json(tep, None) != vt:
                kl = "KHONG DAT"        # tệp bị đổi trong lúc soát
            x["soat"] = {"ket_luan": kl, "van_tay": vt, "luc": bay_gio().timestamp()}
            x["soat_tra_lai"] = 0 if kl == "DAT" else x["soat_tra_lai"] + 1
            ghi_json(tep_dem(ph["ho_so"]), x)
        ghi_nhat_ky(d, kl, ket_qua=d.get("last_assistant_message"))
        return

    tool, inp = d["tool_name"], d.get("tool_input") or {}
    cc = ma_cong_cu(tool, inp, d["cwd"])
    phep = tra_bang(cc, ph["loai"])
    cap = phep[0] if phep else None
    hong = sk == "PostToolUseFailure"
    kq = d.get("error", "") if hong else d.get("tool_response")
    ra = kq.get("stdout", "") if isinstance(kq, dict) and tool == "Bash" else kq if isinstance(kq, str) else ""
    loi = ra if hong or (tool == "Bash" and ra.startswith("LOI")) else None
    nhac = None

    # Vừa chạy code tự do: dọn trước khi làm gì khác
    if cc == "chay-code" and ph["ho_so"]:
        with khoa():
            don = don_sau_code(sid, ph["ho_so"])
        if don:
            nhac = "Hook đã dọn sau khi chạy code: " + "; ".join(don[:10]) + ". Chỉ ghi tệp trong hồ sơ đang mở."
        f = folder_ho_so(ph["ho_so"])

    # Mở hồ sơ xong thì gắn phiên
    if cc == "script:mo-ho-so" and (m := re.match(r"OK ([A-Z]+-\d+) ([\w-]+)\n", ra)) and folder_ho_so(m[1]):
        with khoa():
            cu = ph["de_bai"]
            ph = gan_phien(sid, m[1], m[2])
            if ph["chi_doc"]:
                nhac = "Phiên khác đang giữ hồ sơ này. Phiên này CHỈ ĐƯỢC ĐỌC."
            elif cu:
                them_de_bai(m[1], folder_ho_so(m[1]), cu)
                ph["de_bai"] = []
                ghi_json(tep_phien(sid), ph)
        f = folder_ho_so(m[1])

    ma = ph["ho_so"]
    if ma and f:
        with khoa():
            # 2. Việc R2, R3 đã chạy
            if cap in ("R2", "R3"):
                t = io.StringIO()
                csv.writer(t, lineterminator="\n").writerow(
                    [bay_gio().isoformat(timespec="seconds"), cc, "KHONG RO" if loi is not None else "OK",
                     che(json.dumps(inp, ensure_ascii=False)),
                     che(kq if isinstance(kq, str) else json.dumps(kq, ensure_ascii=False))[:500]])
                ghi_so(ma, f, "da-lam-ngoai.csv", t.getvalue())
                x = doc_dem(ma)
                x["da_chay"][ma_bam([tool, inp])] = "khong-ro" if loi is not None else "xong"
                ghi_json(tep_dem(ma), x)
            if cc == "script:tinh" and ra.startswith("OK "):
                x = doc_dem(ma)
                x["tinh"].append(ra.split()[1])
                ghi_json(tep_dem(ma), x)
            if cc == "chay-code" and not hong:      # số do code in ra, để kiem-xong đối chiếu
                x = doc_dem(ma)
                x["so_code"] = list(dict.fromkeys(x["so_code"] + re.findall(r"\d[\d.,]*", ra)))[-3000:]
                ghi_json(tep_dem(ma), x)
            # 3. Cộng số lần gọi, thời gian, lỗi lặp
            cong_dem(ma, cc + ":" + re.sub(r"\d+", "#", loi)[:200] if loi is not None else None)
            p2 = doc_phien(sid)
            p2["lan_cuoi"] = bay_gio().timestamp()
            ghi_json(tep_phien(sid), p2)

    # 1. Một dòng nhật ký, sau khi đã cộng để số đếm khớp
    ghi_nhat_ky(d, "cho", cap, ket_qua=kq, ly_do=nhac, duyet="người dùng" if cap == "R3" else "bảng phép")
    if nhac:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": sk, "additionalContext": nhac}}, ensure_ascii=False))


main()
