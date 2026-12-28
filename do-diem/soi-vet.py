#!/usr/bin/env python3
"""Soi vết: đọc nhật ký của các lượt chạy thật, xem có bước nào đi ngoài sơ đồ vận hành không, có lượt nào thiếu vết không.
Dùng: soi-vet.py <folder tro-ly-ai>... In số lần mỗi mũi tên đã xảy ra. Thoát khác 0 nếu có bước ngoài sơ đồ.

Sơ đồ: lời nhờ -> Model -> trả lời -> kiểm chứng (sai thì viết lại, tối đa hai lần) -> người dùng thấy
                  Model -> lệnh -> kiểm quyền -> (R3: người soát -> người duyệt) -> chạy -> Model; bị chặn, soát thấy sai, bị từ chối -> Model"""
import collections, json, sys
from pathlib import Path

MUI_TEN = ("trả lời thẳng, không lệnh", "có lệnh rồi trả lời", "kiểm quyền -> chạy", "kiểm quyền -> hỏi người duyệt", "đồng ý -> chạy", "từ chối -> Model", "bị chặn -> Model", "người soát thấy sai -> Model", "kiểm chứng thấy sai -> viết lại")


def soi(goc):
    """(đếm mũi tên, [bước ngoài sơ đồ], số lượt)."""
    dem, la, phien = collections.Counter(), [], collections.defaultdict(list)
    for p in sorted((goc / "agent-logs/nhat-ky").glob("*.jsonl")):
        for d in p.read_text(errors="replace").splitlines():
            try:
                x = json.loads(d)
            except ValueError:
                la.append("dòng nhật ký hỏng")
                continue
            phien[x["phien"]].append(x)
    luot = []
    for v in phien.values():
        t = None
        for d in v:
            if d["quyet"] == "nhan":
                t = []
                luot.append(t)
            elif t is None:
                la.append(f"có việc trước khi có lời nhờ: {d['cong_cu'] or d['su_kien']}")
            else:
                t.append(d)
    for t in luot:
        stop = [i for i, d in enumerate(t) if d["su_kien"] == "Stop"]
        if not stop:
            la.append("lượt không có vết kết thúc")
        else:
            dem[MUI_TEN[1] if any(d["cong_cu"] for d in t) else MUI_TEN[0]] += 1
        cho_duyet, tra = collections.Counter(), 0
        for i, d in enumerate(t):
            q, cap, viec = d["quyet"], d["cap"], (d["cong_cu"], d["tham_so"])
            if q == "chan" and d["su_kien"] == "PreToolUse":
                dem[MUI_TEN[7] if "người soát" in str(d["ly_do"]) else MUI_TEN[6]] += 1
            elif q == "hoi":
                cho_duyet[viec] += 1
                dem[MUI_TEN[3]] += 1
            elif (d["su_kien"] or "").startswith("PostToolUse"):
                if cho_duyet[viec]:
                    cho_duyet[viec] -= 1
                    dem[MUI_TEN[4]] += 1
                elif cap == "R3":
                    la.append(f"việc R3 chạy mà không qua người duyệt: {d['cong_cu']}")
                else:
                    dem[MUI_TEN[2]] += 1
            elif q == "tra lai":
                tra += 1
                dem[MUI_TEN[8]] += 1
                if not any(j > i for j in stop):
                    la.append("bị bắt sửa mà không có bản sửa")
            if i in stop and q != "tra lai" and i < len(t) - 1:
                la.append(f"còn làm sau khi đã kết thúc lượt: {t[i + 1]['cong_cu'] or t[i + 1]['su_kien']}")
        if tra > 2:
            la.append("bị bắt sửa quá hai lần trong một lượt")
        dem[MUI_TEN[5]] += sum(cho_duyet.values())
    # Hook chết thì Claude Code chỉ ghi vào lịch sử trò chuyện, không ai thấy
    for p in (goc.parent / "cfg/projects").glob("*/*.jsonl"):
        for d in open(p, errors="replace"):
            if "hook_non_blocking_error" in d and (a := json.loads(d).get("attachment") or {}).get("type") == "hook_non_blocking_error":
                la.append(f"hook chết ở {a.get('hookEvent')}: {(str(a.get('stderr')).strip().splitlines() or [''])[-1][:120]}")
    return dem, la, len(luot)


if __name__ == "__main__":
    tong, la, n = collections.Counter(), [], 0
    for g in map(Path, sys.argv[1:]):
        a, b, c = soi(g)
        tong += a
        la += [f"{g}: {x}" for x in b]
        n += c
    print(f"{n} lượt nhắn")
    for m in MUI_TEN:
        print(f"{tong[m]:6}  {m}" + ("" if tong[m] else "   (chưa xảy ra lần nào)"))
    print("Bước ngoài sơ đồ:", len(la), *la[:30], sep="\n  " if la else " ")
    sys.exit(bool(la))
