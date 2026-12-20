"""Compare --trace-motion logs at matching playback times, independent of packet arrival."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def read(path):
    tracks = defaultdict(list)
    rosters = []
    passed = False
    for line in Path(path).read_text().splitlines():
        if line.startswith("TRACE "):
            tick, actor, x, y, z, clip = json.loads(line[6:])
            tracks[actor].append((tick, (x, y, z), clip))
        elif line.startswith("ROSTER "):
            rosters.append(json.loads(line[7:]))
        elif line.startswith("PASS "):
            passed = True
        assert "SCRIPT ERROR" not in line
    assert passed and len(rosters) == 2 and len(tracks) == 2, path
    return tracks, rosters


def compare(left, right):
    tracks, before_after = read(left)
    others, peer_rosters = read(right)
    assert before_after == peer_rosters and tracks.keys() == others.keys()
    for actor, track in tracks.items():
        peer = others[actor]
        j = 0
        errors = []
        for tick, pos, clip in track:
            while j+1 < len(peer) and peer[j+1][0] <= tick:
                j += 1
            if peer[j][0] > tick or tick - peer[j][0] > 1:
                continue
            t, xyz, other_clip = peer[j]
            # One server tick permits 4 cm of travel at the normal walking speed.
            errors.append(math.dist(pos, xyz))
            assert errors[-1] < .06, (actor, tick, pos, xyz)
        assert len(errors) > len(track)*.25
        for samples in (track, peer):
            for (_, prev, _), (tick, pos, clip) in zip(samples, samples[1:]):
                if math.dist(pos, prev) > .005:
                    assert clip == 'Walk', (actor, tick, clip)
        print(actor, len(errors), 'samples, max distance %.3f m' % max(errors))


if __name__ == '__main__':
    compare(*sys.argv[1:])
