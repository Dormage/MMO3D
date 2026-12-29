#!/usr/bin/env python3
"""Start the staged server once in a copy, with an empty database:  check_start.py FOLDER"""
import pathlib, shutil, socket, subprocess, sys, tempfile, time

def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return str(sock.getsockname()[1])

with tempfile.TemporaryDirectory() as folder:
    root = pathlib.Path(folder) / "game"
    root.mkdir()
    for part in pathlib.Path(sys.argv[1]).resolve().iterdir():
        if part.name == "backend_v2":
            shutil.copytree(part, root / part.name)  # The server writes here.
        else:
            (root / part.name).symlink_to(part)
    log = pathlib.Path(folder) / "log"
    with log.open("w") as out:
        server = subprocess.Popen([root / "bin/mmobpg-server", port(), "--bind", "127.0.0.1", "--root", root,
                                   "--db", root.parent / "db.sqlite", "--dashboard-port", port()], stdout=out, stderr=out)
        until = time.time() + 60
        while server.poll() is None and "Dashboard:" not in log.read_text() and time.time() < until:
            time.sleep(.2)
        started = server.poll() is None and "Dashboard:" in log.read_text()
        server.terminate()
        server.wait()
    if not started:
        sys.exit("The server does not start with these files, so nothing was uploaded:\n" + log.read_text()[-800:])
print("The staged server starts")
