"""Minimal client for the Blender MCP add-on's null-byte TCP protocol (port 9876)."""
import json, socket, sys

def execute(code: str, host="127.0.0.1", port=9876, timeout=300, strict_json=True):
    req = {"type": "execute", "code": code, "strict_json": strict_json}
    with socket.create_connection((host, port), timeout=10) as s:
        s.sendall(json.dumps(req).encode() + b"\0")
        s.settimeout(timeout)
        buf = bytearray()
        while b"\0" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf.extend(chunk)
    if b"\0" not in buf:
        raise RuntimeError("no complete response: %r" % bytes(buf[:400]))
    return json.loads(bytes(buf.split(b"\0", 1)[0]))

if __name__ == "__main__":
    code = sys.stdin.read()
    res = execute(code)
    print(json.dumps(res, indent=2)[:20000])
