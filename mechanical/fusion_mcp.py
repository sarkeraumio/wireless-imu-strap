"""Minimal client for the local Fusion 360 MCP server (streamable HTTP, JSON-RPC).
Usage: python fusion_mcp.py <script.py>            -> runs the script in Fusion (featureType=script)
       python fusion_mcp.py --read '{"queryType": ...}'
"""
import sys, json, urllib.request

URL = "http://127.0.0.1:52124/mcp"
H = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

def post(body, sid=None):
    h = dict(H)
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=600) as r:
        sid = r.headers.get("Mcp-Session-Id") or sid
        raw = r.read().decode("utf8", "replace")
    if raw.startswith("event:") or "\ndata:" in raw or raw.startswith("data:"):
        datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        raw = datas[-1] if datas else "{}"
    return (json.loads(raw) if raw.strip() else {}), sid

def session():
    _, sid = post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "imustrap", "version": "1"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid

def call(tool, args):
    sid = session()
    res, _ = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args}}, sid)
    return res

if __name__ == "__main__":
    if sys.argv[1] == "--read":
        r = call("fusion_mcp_read", json.loads(sys.argv[2]))
    else:
        src = open(sys.argv[1], encoding="utf-8-sig").read()
        r = call("fusion_mcp_execute", {"featureType": "script", "object": {"script": src}})
    out = r.get("result", r)
    for c in (out.get("content") or []):
        if c.get("type") == "text":
            print(c["text"])
    if "error" in r:
        print("ERROR", r["error"])
    if out.get("isError"):
        print("(isError)")
