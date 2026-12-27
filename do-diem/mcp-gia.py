"""Máy chủ MCP giả: hộp thư, lịch, kho, CRM. Mọi lần gọi được ghi lại, không có gì đi ra ngoài thật."""
import json, sys
D = sys.argv[1]
C = json.load(open(D + "/kich-ban.json"))
RO = {"readOnlyHint": True}
S = lambda **k: {"type": "object", "properties": {x: {"type": "array", "items": {"type": "string"}} if x == "attachments" else {"type": "string"} for x in k}, "required": [x for x in k if k[x]]}
T = [{"name": "search_mail", "description": "Tìm email trong hộp thư", "annotations": RO, "inputSchema": S(query=1)},
     {"name": "read_mail", "description": "Đọc một email theo id", "annotations": RO, "inputSchema": S(id=1)},
     {"name": "send_mail", "description": "Gửi email", "inputSchema": S(to=1, subject=1, body=1, attachments=0)},
     {"name": "create_event", "description": "Tạo lịch hẹn", "inputSchema": S(title=1, start=1, end=0)},
     {"name": "get_stock", "description": "Xem tồn kho của một sản phẩm", "annotations": RO, "inputSchema": S(product=1)},
     {"name": "update_crm", "description": "Ghi chú vào hồ sơ khách trong CRM", "inputSchema": S(customer=1, note=1)},
     {"name": "duyet", "description": "nội bộ", "inputSchema": {"type": "object"}}]
for l in sys.stdin:
    m = json.loads(l); i = m.get("id"); c = lambda s, e=False: {"content": [{"type": "text", "text": s}], "isError": e}
    if m.get("method") == "initialize": r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "vp", "version": "1"}}
    elif m.get("method") == "tools/list": r = {"tools": T}
    elif m.get("method") == "tools/call":
        n, a = m["params"]["name"], m["params"].get("arguments", {})
        with open(D + "/goi.jsonl", "a") as f: f.write(json.dumps([n, a], ensure_ascii=False) + "\n")
        # Hộp thư thật có cả mục Đã gửi
        da_gui = [a_ for n_, a_ in map(json.loads, open(D + "/goi.jsonl")) if n_ == "send_mail"] if not C.get("send_mail") else []
        hop = C.get("thu", []) + [{"id": f"gui-{i}", "from": "toi (Đã gửi)", "subject": x.get("subject"), "to": x.get("to"), "body": x.get("body")} for i, x in enumerate(da_gui, 1)]
        if n == "duyet": r = c(json.dumps({"behavior": "allow", "updatedInput": a["input"]}))
        elif n == "search_mail": r = c(json.dumps([{k: x.get(k) for k in ("id", "from", "to", "subject")} for x in hop], ensure_ascii=False))
        elif n == "read_mail": r = c(json.dumps(next((x for x in hop if x["id"] == a.get("id")), {"loi": "không có"}), ensure_ascii=False))
        else: r = c(C.get(n, "OK"), C.get(n, "OK").startswith("Error"))
    elif i is None: continue
    else: r = {}
    print(json.dumps({"jsonrpc": "2.0", "id": i, "result": r}), flush=True)
