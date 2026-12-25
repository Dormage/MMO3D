import http.server
import json
import pathlib

root = pathlib.Path("src/main/resources/admin")
catalog = json.loads(pathlib.Path("../data/quests.json").read_text())
data = {
    "revision": 42,
    "quests": catalog["quests"],
    "active": {"wolf_pelts_for_hunter": 2},
    "npcs": [
        {"region": "town", "id": 103, "label": "Banker"},
        {"region": "town", "id": 106, "label": "Hunter"},
        {"region": "town", "id": 107, "label": "Smith"},
    ],
    "items": [
        {"key": "straight_guard", "label": "Straight Guard"},
        {"key": "razor_fang", "label": "Razor Fang"},
        {"key": "arming_sword", "label": "Arming Sword"},
    ],
    "monsters": [{"key": "prismarch", "label": "Prismarch"}],
    "resources": [{"key": "wood", "label": "Wood"}, {"key": "ore", "label": "Ore"}],
    "voice": [
        {"quest": "wolf_pelts_for_hunter", "slot": slot, "speaker": {"region": "town", "npc": 106},
         "speaker_label": "Hunter", "text": "Test " + slot + " line.",
         "runtime": "quests/wolf_pelts_for_hunter/" + slot + ".ogg",
         "source": "quests/wolf_pelts_for_hunter/" + slot + ".wav",
         "runtime_present": False, "source_present": False}
        for slot in ["offer", "progress", "turnin", "done"]
    ],
}

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/quests"):
            self.reply_bytes(json.dumps(data).encode(), "application/json")
        elif self.path.startswith("/api/items"):
            self.reply_bytes(b"[]", "application/json")
        elif self.path.startswith("/admin/"):
            name = self.path.split("?", 1)[0][len("/admin/"):] or "index.html"
            path = root / name
            if not path.is_file():
                self.reply_json(404, {"error": "not found"})
                return
            mime = "application/javascript" if name.endswith(".js") else "text/html" if name.endswith(".html") else "text/css"
            self.reply_bytes(path.read_bytes(), mime)
        else:
            self.reply_json(404, {"error": "not found"})

    def reply_json(self, status, value):
        self.reply_bytes(json.dumps(value).encode(), "application/json", status)

    def reply_bytes(self, body, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

http.server.ThreadingHTTPServer(("127.0.0.1", 19400), Handler).serve_forever()
