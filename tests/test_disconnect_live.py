#!/usr/bin/env python3
"""Freeze a game client like a lost connection: sign in again, disconnect it as
admin, and let the server notice by itself. Needs a release build of the server."""
import os, pathlib, secrets, shutil, signal, sys, tempfile, time
from contextlib import ExitStack
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.get("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
os.environ["GODOT"] = GODOT  # The server exports navigation maps with it.
with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    shutil.copytree(BACKEND / "maps", base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()
    password = secrets.token_hex(8)
    api = stack.enter_context(server(tmp, port))
    count = 0

    def join(*extra):
        global count
        count += 1
        home, log = str(tmp / f"home{count}"), tmp / f"client{count}.log"
        env = dict(os.environ, XDG_DATA_HOME=home, XDG_CONFIG_HOME=home, LINK_PASSWORD=password)
        client = stack.enter_context(process(
            [GODOT, "--headless", "--path", str(ROOT), "--audio-driver", "Dummy", "--script",
             "tests/test_disconnect_live.gd", "--", f"--server=ws://127.0.0.1:{port}", *extra], log, env=env))
        # A frozen client cannot end when asked to.
        stack.callback(lambda: client.poll() is None and client.send_signal(signal.SIGCONT))
        for _ in range(600):
            if "READY" in log.read_text():
                return client
            if client.poll() is not None:
                break
            time.sleep(.1)
        sys.exit("Could not join\n" + log.read_text()[-2000:])

    players = lambda: api("api/players")

    first = join("--sign-up")
    assert len(players()) == 1
    first.send_signal(signal.SIGSTOP)
    second = join()
    assert len(players()) == 1
    print("ok: signing in again replaces the frozen client")

    second.send_signal(signal.SIGSTOP)
    print("ok:", api("api/disconnect", {"characterId": players()[0]["character_id"]})["message"])
    time.sleep(.5)
    assert not players()
    first.send_signal(signal.SIGCONT)
    second.send_signal(signal.SIGCONT)
    time.sleep(8)
    assert not players(), "a disconnected client came back by itself"
    print("ok: old clients do not slip back in")

    third = join()
    time.sleep(6)
    assert len(players()) == 1
    third.send_signal(signal.SIGSTOP)
    began = time.time()
    while players():
        assert time.time() - began < 75, "dead client still in the world"
        time.sleep(.5)
    print(f"ok: the server removed a dead client after {time.time() - began:.0f} s")
