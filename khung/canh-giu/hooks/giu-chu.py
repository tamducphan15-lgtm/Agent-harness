"""MessageDisplay. Giữ câu trả lời lại, chờ kiem-xong kiểm xong mới cho hiện. Có chỗ sai thì không hiện, trợ lý viết lại.
Chạy theo từng mẩu chữ nên phải nhẹ. Hỏng hay quá giờ thì hiện nguyên câu trả lời kèm lời báo là chưa kiểm, không bao giờ nuốt mất chữ."""
import hashlib, json, os, signal, subprocess, sys, time
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
GIU = GOC / "agent-logs" / "giu"          # <mã tin>.txt: chữ đang giữ. <phiên>.json: kiem-xong báo đang kiểm câu nào, kết quả ra sao
CHO_STOP, CHO_KIEM = 1.5, 45


def dau(chu):
    return hashlib.sha256(" ".join(chu.split()).encode()).hexdigest()


def hien(chu):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "MessageDisplay", "displayContent": chu}}, ensure_ascii=False), flush=True)


def doc(p):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


def tu_kiem(sid, chu, ma):
    """kiem-xong không chạy cùng lúc: hoặc app chỉ gọi nó sau khi chữ đã hiện, hoặc đây là câu nói giữa chừng. Kiểm ngay tại đây rồi để kết quả lại cho nó dùng."""
    r = subprocess.run([sys.executable, "-B", str(GOC / "canh-giu/hooks/kiem-xong.py"), "--rieng"], input=json.dumps({"session_id": sid, "last_assistant_message": chu}), capture_output=True, text=True)
    x = json.loads(r.stdout)
    p = GIU / f"{sid}.treo"
    p.write_text(json.dumps([*(doc(p) or []), {"ma": ma, **x}], ensure_ascii=False))
    hien("" if x["giu"] else chu + (f"\n\n{x['ghi']}" if x["ghi"] else ""))


def main():
    d = json.load(sys.stdin)
    sid, agent = d["session_id"], str(GOC / "cong-viec")
    if not ((GOC / "agent-logs/phien" / f"{sid}.json").exists() or os.path.realpath(d.get("cwd") or "/").startswith(agent)):
        return
    GIU.mkdir(parents=True, exist_ok=True)
    kho, kq, co = GIU / f"{d['message_id']}.txt", GIU / f"{sid}.json", GIU / f"{sid}.co"
    kieu = co.read_text() if co.exists() else ""         # cửa sổ này giữ được chữ. "sau": kiem-xong chỉ chạy sau khi chữ đã hiện (app dùng SDK)
    if not co.exists():
        co.write_text("")
    if not d["final"]:
        with open(kho, "a") as f:
            f.write(d["delta"])
        return hien("")
    chu = (kho.read_text() if kho.exists() else "") + d["delta"]
    het_gio = lambda *_: (hien(chu + "\n\n⚠ Chưa kịp kiểm lại câu trả lời này."), os._exit(0))
    signal.signal(signal.SIGALRM, het_gio)
    signal.alarm(CHO_KIEM + 5)
    try:
        kho.unlink(missing_ok=True)
        ma, t = dau(chu), time.time()
        while (x := doc(kq)).get("ma") != ma:          # kiem-xong chạy cùng lúc với mẩu cuối. Không thấy nó thì đây là câu nói giữa chừng, chưa phải câu trả lời
            if kieu == "sau" or time.time() - t > CHO_STOP:
                return tu_kiem(sid, chu, ma)
            time.sleep(0.05)
        while "giu" not in x:
            if time.time() - t > CHO_KIEM:
                return het_gio()
            time.sleep(0.1)
            x = doc(kq)
        kq.unlink(missing_ok=True)          # mỗi kết quả dùng một lần: trợ lý có thể viết lại y hệt câu cũ
        hien("" if x["giu"] else chu + (f"\n\n{x['ghi']}" if x.get("ghi") else ""))
    except Exception:
        hien(chu + "\n\n⚠ Chưa kiểm được câu trả lời này.")


main()
