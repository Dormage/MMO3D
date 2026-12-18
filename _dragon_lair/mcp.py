import json, socket, sys
def call(code, timeout=300):
    req = json.dumps({"type": "execute", "code": code, "strict_json": False}) + "\0"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(("localhost", 9876))
        s.sendall(req.encode())
        buf = bytearray()
        while True:
            c = s.recv(65536)
            if not c: break
            buf.extend(c)
            if b"\0" in buf: break
    line, _, _ = bytes(buf).partition(b"\0")
    return json.loads(line)
if __name__ == "__main__":
    code = sys.stdin.read()
    r = call(code)
    print("STATUS", r.get("status"))
    if r.get("stdout"): print(r["stdout"])
    if r.get("stderr"): print("STDERR", r["stderr"])
    if r.get("result") is not None: print("RESULT", r["result"])
    if r.get("message"): print("MESSAGE", r["message"])
