"""Verify both views against authoritative movement at each client's playback tick."""
import json
import math
import sys
from pathlib import Path


def position(line):
    tick, actor, x, y, z = map(int, line.split()[1:])
    return (tick, actor), (x, y, z)


def compare(folder):
    expected = [f"BOTH {line.split()[0]} {direction}"
                for line in (folder / "server/legs").read_text().splitlines()
                for direction in (1, 0)]
    lengths = {}
    for line in (folder / "server/legs").read_text().splitlines():
        name, *points = line.split()
        cells = [tuple(map(int, point.split(","))) for point in points]
        lengths[name] = sum(math.dist(a[::2], b[::2]) for a,b in zip(cells,cells[1:])) / 1000
    with (folder / "server.log").open() as log:
        server = dict(position(line) for line in log if line.startswith("POS "))
    players = {actor for tick, actor in server}
    assert len(players) == 2
    for role in ("lead", "observer"):
        maximum = 0
        lead = 0
        count = 0
        updates = 0
        arrivals = []
        passed = False
        walked = set()
        previous = {}
        distances = {}
        start_tick = None
        for line in (folder / role).read_text().splitlines():
            assert "ERROR:" not in line, line
            if line.startswith("POS "):
                key, point = position(line)
                assert server[key] == point, (role, key, server[key], point)
                updates += 1
            elif line.startswith("TRACE "):
                tick, actor, x, y, z, clip, *base = json.loads(line[6:])
                if start_tick is None:
                    start_tick = tick
                start = math.floor(tick / 5) * 5
                a = server[start, actor]
                b = server[start+5, actor]
                fraction = (tick - start) / 5
                pos = (x, y, z)
                reference = [(u+(v-u)*fraction)/1000 for u,v in zip(a,b)]
                lead = max(lead, math.dist(pos, base))
                assert lead <= 1.201, (role, tick, actor, pos, base)
                delta = math.dist(base, reference)
                assert delta < .001, (role, tick, actor, pos, reference)
                maximum = max(maximum, delta)
                count += 1
                if actor in previous:
                    distances[actor] += math.dist(previous[actor][::2], pos[::2])
                if actor in previous and math.dist(previous[actor], pos) > .005:
                    assert clip == 'Walk', (role, tick, actor, clip)
                    walked.add(actor)
                previous[actor] = pos
            elif line.startswith("GO "):
                previous.clear()
                distances = dict.fromkeys(players, 0.)
                start_tick = None
                walked.clear()
            elif line.startswith("BOTH "):
                assert walked == players, (line, walked)
                length = lengths[line.split()[1]]
                for actor, distance in distances.items():
                    assert abs(distance-length)<max(.5, length*.05), (role, actor, line, distance, length)
                # Four metres per second, plus one second for input and playback.
                assert tick-start_tick < length*25+100, (role, line, tick-start_tick, length)
                arrivals.append(line)
            elif line.startswith("PASS "):
                passed = True
        assert passed and arrivals == expected and updates and count, (role, arrivals)
        print(folder, role, len(arrivals), "legs", updates, "positions", count,
              "frames, max playback error %.6f m, visual lead %.3f m" % (maximum, lead))


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
