"""Stop. Kiểm câu trả lời và tệp vừa làm trước khi người dùng thấy: code kiểm phép tính, nguồn của số, tệp có thật, luật khoá; AI độc lập soát với nguồn.
Sai thì trợ lý viết lại, tối đa hai lần mỗi lượt. giu-chu giữ chữ trên màn hình trong lúc chờ kết quả ở đây."""
import contextlib, hashlib, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from so import *
from giu_cay import nhan_du_an
from sap_xep import goi_neu_can
from soi_so import soi
from nguoi_soat import soat_tra_loi


def trich(cuoi):
    """Đoạn trích trong câu trả lời thường là bản nháp gửi khách."""
    return "\n".join(d.lstrip("> ") for d in cuoi.splitlines() if d.lstrip().startswith(">"))


def tep_moi(ph, f):
    return [p for p in sorted(f.iterdir()) if p.is_file() and not p.is_symlink() and p.stat().st_mtime >= ph["luot"]
            and p.name not in TEP_HE_THONG | {"nguon.md"} and p.suffix.lower() in (".md", ".txt", ".docx", ".pptx", ".xlsx", ".pdf")] if f else []


def vuot_muc(ph, cuoi):
    """Khoá theo số với bản nháp và tệp vừa làm. Chỉ tốn một lượt AI nhỏ khi người dùng có khoá loại này."""
    ds = khoa_so()
    chu = "\n".join([trich(cuoi), *map(chu_luu, tep_moi(ph, folder_du_an(ph["du_an"])))]).strip() if ds else ""
    try:
        return [f"\"{c}\" là mức {v}, vượt giới hạn {t}" for c, v, t in soi(chu, ds)] if chu else []
    except Exception:           # AI không trả lời được: lúc gửi còn soi lần nữa
        return []


def kiem(sid, ph, f, cuoi):
    """(các vấn đề, {tệp: {số: nguồn}}, [số trong tệp mà code không truy được nguồn])."""
    vd, nguon, ngo, kho = [], {}, [], doc_kho([sid, ph["du_an"]])
    nho = [x for _, l in ph["de_bai"][-3:] for x in moi_so(l)]
    lan = "\n".join(l for _, l in ph["de_bai"][-6:])
    nho += cach_ngay(lan, cuoi)
    for v in tong_don(lan, cuoi, ty_le()):
        kho.setdefault(v, "tính từ đơn giá trong nguồn")
    for p in tep_moi(ph, f):
        try:
            chu = doc_chu(p)
        except Exception:
            vd.append(f"{p.name} hỏng, không mở được")
            continue
        vd += [f"{p.name} phạm luật: {x}" for x in soat_luat(chu or "")] + [f"{p.name} tính sai: {x}" for x in tinh_sai(chu or "")]
        if p.suffix.lower() in (".xlsx", ".pdf"):
            continue
        la, nguon[p.name] = soat_so(chu or "", kho, ty_le(), nho)
        ngo += [f"{x} ({p.name})" for x in la[:12]]
    vd += [f"đoạn nháp phạm luật: {x}" for x in soat_luat(trich(cuoi))]
    vd += [f"câu trả lời tính sai: {x}" for x in tinh_sai(cuoi)]
    # Tệp được nhắc như kết quả mà không có thật
    neu = {x.lstrip("(.-") for x in re.findall(r"[\w.()-]+\.(?:docx|xlsx|pptx|pdf)\b", cuoi)}
    if neu:
        # Tên có dấu cách, có dấu hay không cũng là một. Tệp thấy trong hộp thư, trong lời người dùng cũng là có thật
        gon = lambda s: re.sub(r"[\s_-]+", "-", khong_dau(s).lower())
        co = "\n".join([gon(p.name) for p in AGENT.rglob("*") if p.is_file()] + [gon(l) for _, l in ph["de_bai"]] +
                       [gon(d) for t in sorted(NHAT_KY.glob("*.jsonl"))[-2:] for d in open(t, errors="replace") if f'"phien": "{sid}"' in d and '"cong_cu": "mcp__' in d and '"PostToolUse"' in d])
        if thieu := sorted(n for n in neu if gon(n) not in co):
            vd.append("câu trả lời nhắc tới tệp không có thật: " + ", ".join(thieu))
    return vd, nguon, ngo


SUA_TOI_DA = 2          # số lần bắt trợ lý viết lại trong một lượt


def nguon_da_doc(sid):
    """Kết quả các công cụ trợ lý vừa dùng, lấy từ nhật ký, để người soát có cái mà đối chiếu."""
    ra = []
    for p in sorted(NHAT_KY.glob("*.jsonl"))[-2:]:
        with open(p, "rb") as f:
            f.seek(max(0, p.stat().st_size - 3_000_000))
            for d in f.read().decode("utf-8", "replace").splitlines():
                if f'"phien": "{sid}"' in d and '"PostToolUse' in d:
                    with contextlib.suppress(ValueError):
                        x = json.loads(d)
                        ra.append(f"[{x['cong_cu']}] {x['ket_qua']}" + (f" ({x['ly_do']})" if x["ly_do"] else ""))
    return "\n".join(ra[-30:])


def soat_chu(sid, ph, cuoi, ngo, giua=False):
    """AI độc lập soát câu trả lời và tệp vừa làm với nguồn: ([lỗi], lời báo khi không soát được). Chuyện phiếm, không số liệu thì bỏ qua.
    ngo: số code không truy được nguồn. Code chỉ nêu ra, đúng hay sai để AI phán, vì kỳ góp cuối hay số làm tròn thì code không hiểu."""
    tep = "\n\n".join(f"### {p.name}\n{chu_luu(p)[:6000]}" for p in tep_moi(ph, folder_du_an(ph["du_an"])))
    khong_ro = ["số chưa rõ nguồn: " + ", ".join(ngo)] if ngo else []
    if os.environ.get("HARNESS_THU") or (tra_bang("nguoi-soat", []) or ("",))[0] == "CAM":
        return khong_ro, ""
    if not tep and (len(cuoi) < 80 or cuoi.rstrip().endswith(":") or not (cac_so(cuoi) or doc_dem(khoa_dem(ph, sid))["goi"])):
        return [], ""
    loi = ph["de_bai"][-1][1] if ph["de_bai"] else ""
    truoc = "\n".join([*(f"Chủ [{g}]: {l}" for g, l in ph["de_bai"][-8:-1]), *([f"Trợ lý trả lời gần nhất: {ph['noi_truoc'][-1800:]}"] if ph.get("noi_truoc") else [])])
    try:
        kq = soat_tra_loi(cuoi, loi, truoc, moi_luat(), nguon_da_doc(sid), lien_quan(loi[-1500:] + "\n" + cuoi + "\n" + tep[:3000]), "\n".join(da_lam_ngoai()) or "(chưa làm gì ra ngoài)",
                          f"{bay_gio():%H:%M %d/%m/%Y}", giay=35, giua=giua, tep=tep, la=ngo)
        return [f"\"{t}\": {v}" for t, v in kq], ""
    except Exception:
        return [], "⚠ Chưa có người soát lại câu này (AI không trả lời được)." + (f" Code thấy {khong_ro[0]}." if ngo else "")


def soat_ca_hai(sid, ph, cuoi, giua=False):
    """Code kiểm trước, rồi AI đọc: ([lỗi], {tệp: {số: nguồn}}, lời báo khi không soát được)."""
    vd, nguon, ngo = kiem(sid, ph, folder_du_an(ph["du_an"]), cuoi)
    with ThreadPoolExecutor(2) as nhom:
        a, b = nhom.submit(vuot_muc, ph, cuoi), nhom.submit(soat_chu, sid, ph, cuoi, ngo, giua)
        loi, ghi = b.result()
        return vd + a.result() + loi, nguon, ghi


con_nghi = lambda vd: "⚠ Người soát vẫn còn nghi, bạn nên xem lại: " + "; ".join(vd)


def bao_giu(sid, cuoi, **k):
    """Nói cho giu-chu biết đang kiểm câu nào, và kiểm xong thì có cho hiện không."""
    p = LOGS / "giu" / f"{sid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    ghi_json(p, {"ma": hashlib.sha256(" ".join(cuoi.split()).encode()).hexdigest(), **k})


def main():
    d = doc_vao()
    if not trong_pham_vi(d):
        return
    sid, cuoi = d["session_id"], d.get("last_assistant_message") or ""
    if "--rieng" in sys.argv:           # giu-chu hỏi: câu này có được hiện không
        ph = doc_phien(sid)
        vd, _, ghi = soat_ca_hai(sid, ph, cuoi, giua=True)
        giu = bool(vd) and ph["da_nhac"] < SUA_TOI_DA
        return print(json.dumps({"giu": giu, "vd": vd, "ghi": con_nghi(vd) if vd and not giu else ghi}, ensure_ascii=False))
    bao_giu(sid, cuoi)
    giu, ghi = False, ""
    try:
        ra = kiem_luot(d, sid, cuoi)
        giu, ghi = ra.get("decision") == "block", ra.pop("ghi", "")
        if ra:
            print(json.dumps(ra, ensure_ascii=False))
    finally:            # hook có hỏng thì câu trả lời vẫn phải hiện ra
        if (p := LOGS / "giu" / f"{sid}.co").exists() and p.read_text() == "sau":
            (LOGS / "giu" / f"{sid}.json").unlink(missing_ok=True)          # chữ đã hiện từ trước, không ai chờ kết quả này
        else:
            bao_giu(sid, cuoi, giu=giu, ghi=ghi)


def kiem_luot(d, sid, cuoi):
    """Kiểm câu trả lời và các tệp của lượt này. Trả về phần in ra cho Claude Code, và ghi: câu cần kèm dưới câu trả lời."""
    treo, ma = LOGS / "giu" / f"{sid}.treo", hashlib.sha256(" ".join(cuoi.split()).encode()).hexdigest()
    da = doc_json(treo, [])             # những câu giu-chu đã tự kiểm trong lượt này
    treo.unlink(missing_ok=True)
    with khoa():                        # code vừa chạy thì dọn trước, để tệp đã nằm đúng chỗ
        ph = doc_phien(sid)
        if (c := doc_dem(kd := khoa_dem(ph, sid))["code"]) and not c["xong"]:
            don_sau_code(sid, kd)
    ph = doc_phien(sid)
    if ph["chi_doc"]:
        vd, nguon, ghi = [], {}, ""
    elif cau := next((x for x in da if x["ma"] == ma), None):
        (LOGS / "giu" / f"{sid}.co").write_text("sau")
        vd, nguon, ghi = cau["vd"], kiem(sid, ph, folder_du_an(ph["du_an"]), cuoi)[1], cau["ghi"]
    else:
        vd, nguon, ghi = soat_ca_hai(sid, ph, cuoi)          # gọi AI thì không giữ khoá, để phiên khác khỏi chờ
    vd = [*vd, *(f"đoạn nói giữa chừng bị giữ lại, viết lại phần đó cho đúng: {v}" for x in da if x["ma"] != ma and x["giu"] for v in x["vd"])]
    with khoa():
        ph = doc_phien(sid)
        f = folder_du_an(ph["du_an"])
        if ph["chi_doc"]:
            ph["dang_do"] = None
            ghi_json(tep_phien(sid), ph)
            ghi_khong_duyet(sid)
            ghi_nhat_ky(d, "dat", ket_qua=cuoi)
            return {}
        ph["tra_loi"] = " ".join(che(cuoi).split())[-700:]        # để tiếp tân hiểu câu nối tiếp ở lượt sau
        ph["dang_do"] = None
        ghi_json(tep_phien(sid), ph)
        ghi_khong_duyet(sid)
        ph = doc_phien(sid)
        # Nguồn của từng số do hook ghi, không lấy từ lời agent
        if f and any(nguon.values()):
            cu = (f / "nguon.md").read_text() if (f / "nguon.md").is_file() and not (f / "nguon.md").is_symlink() else ""
            phan = {m[1]: m[0] for m in re.finditer(r"(?ms)^## (.+?)$.*?(?=^## |\Z)", cu)}
            for ten, ds in nguon.items():
                phan[ten] = f"## {ten}\n" + "".join(f"- {s}: {n}\n" for s, n in ds.items()) + "\n"
            ghi_tep(f / "nguon.md", "# Nguồn của các con số (hook tự ghi)\n\n" + "".join(phan.values()))
        if f:           # để phiên sau làm tiếp dự án này vẫn truy được nguồn
            p, moi = LOGS / "so" / f"{ph['du_an']}.json", doc_json(LOGS / "so" / f"{sid}.json", {"kho": {}})["kho"]
            ghi_json(p, {"kho": {**moi, **doc_json(p, {"kho": {}})["kho"]}})
        ra, giu_duoc = {"ghi": ghi} if ghi else {}, (LOGS / "giu" / f"{sid}.co").exists()
        if vd and ph["da_nhac"] < SUA_TOI_DA:
            ph["da_nhac"] += 1
            ghi_json(tep_phien(sid), ph)
            ds = "\n- " + "\n- ".join(vd)
            ra = {"decision": "block", "reason": f"Đang viết lại cho đúng, bạn chưa cần đọc gì:{ds}" if giu_duoc else
                  f"Bản vừa rồi có chỗ cần sửa, trợ lý đang sửa lại:{ds}\n(Trợ lý: tra hoặc tính lại rồi viết lại trọn bản đúng. Câu đầu nói ngắn gọn đã sửa gì, để người dùng biết bỏ bản trên.)"}
        elif vd:            # sửa mãi chưa xong thì phải nói ra, không được lặng lẽ cho qua
            ra["ghi" if giu_duoc else "systemMessage"] = con_nghi(vd)
        if not ra.get("decision"):
            ph["noi_truoc"] = che(cuoi)[-3000:]          # chỉ nhớ câu người dùng đã thấy
            ghi_json(tep_phien(sid), ph)
    if not ra.get("decision"):
        nhan_du_an(f)
        goi_neu_can()               # người dùng vừa thả thêm tệp giữa phiên thì cũng rà
    if ra.get("decision") or vd:
        ghi_nhat_ky(d, "tra lai" if ra.get("decision") else "cho dung", ket_qua=(ra.get("reason") or "; ".join(vd)) + "\n---\n" + cuoi)
    else:               # câu trả lời cũng là một bước: sau này lần lại được đã nói gì
        with contextlib.suppress(OSError):
            ghi_nhat_ky(d, "dat", ket_qua=cuoi)
    return ra


main()
