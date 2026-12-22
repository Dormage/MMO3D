"""Run Python inside the running Unreal Editor (Python remote execution must be on in the project settings).

    uv run python -m tools.ue -c "import unreal; print(unreal.SystemLibrary.get_engine_version())"
    uv run python -m tools.ue path/to/script.py [args passed as sys.argv]

Uses the engine's own remote_execution client (UE_ROOT, default /Users/Shared/Epic Games/UE_5.8). On macOS the
editor binds its discovery socket to 127.0.0.1, which filters multicast packets, so discovery messages are also sent
straight to 127.0.0.1 and the client socket binds to all interfaces.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
from pathlib import Path

UE_ROOT = Path(os.environ.get("UE_ROOT", "/Users/Shared/Epic Games/UE_5.8"))
sys.path.insert(0, str(UE_ROOT / "Engine/Plugins/Experimental/PythonScriptPlugin/Content/Python"))
import remote_execution as rex  # noqa: E402

_Broadcast = rex._RemoteExecutionBroadcastConnection
_send = _Broadcast._broadcast_message


def _init_any(self):
    c, (group, port) = self._config, self._config.multicast_group_endpoint
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    s.bind(("", port))  # not the loopback address: a socket bound to a unicast address misses the multicast replies
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, c.multicast_ttl)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(c.multicast_bind_address))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton(c.multicast_bind_address))
    s.settimeout(0.1)
    self._broadcast_socket = s


def _send_both(self, message):
    _send(self, message)
    self._broadcast_socket.sendto(message.to_json_bytes(), ("127.0.0.1", self._config.multicast_group_endpoint[1]))


_Broadcast._init_broadcast_socket = _init_any
_Broadcast._broadcast_message = _send_both


def run(code: str, timeout: float = 10.0) -> dict:
    """Run code (a whole script) in the editor; returns {"success", "result", "output": [{"type", "output"}]}."""
    r = rex.RemoteExecution()
    r.start()
    try:
        t = time.time()
        while not r.remote_nodes:
            if time.time() - t > timeout:
                raise SystemExit("no Unreal Editor found (is it running with Python remote execution on?)")
            time.sleep(0.2)
        r.open_command_connection(r.remote_nodes[0]["node_id"])
        return r.run_command(code, unattended=True, exec_mode=rex.MODE_EXEC_FILE)
    finally:
        r.stop()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("script", nargs="?")
    ap.add_argument("args", nargs=argparse.REMAINDER)
    ap.add_argument("-c", dest="code")
    a = ap.parse_args(argv)
    if a.code:
        code = a.code
    else:
        p = Path(a.script).resolve()
        args = [str(Path(x).resolve()) if Path(x).exists() else x for x in a.args]  # the editor runs elsewhere
        code = f"import sys; sys.argv = {json.dumps([str(p)] + args)}\n" + p.read_text()
    res = run(code)
    for o in res.get("output", []):
        print(o["output"], end="" if o["output"].endswith("\n") else "\n")
    if not res.get("success"):
        print(res.get("result"), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
