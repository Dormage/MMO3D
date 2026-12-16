"""Compare player and observer logs from the sky, desert or Kharoz encounters."""
import ast
import sys
from pathlib import Path


def checked_lines(path):
    lines = Path(path).read_text().splitlines()
    for line in lines:
        if line.startswith(("ERROR:", "SCRIPT ERROR:", "Leaked instance:", "Resource still in use:")) or "ObjectDB instances were leaked" in line:
            raise AssertionError(f"{path}: {line}")
    return lines


def king(path):
    lines = checked_lines(path)
    seals = [line for line in lines if line.startswith("KING_OK ")]
    # A combat snapshot can be displayed on several successive physics frames.
    contacts = list(dict.fromkeys(line for line in lines if line.startswith("CONTACT ")))
    assert len(seals) == 1 and contacts, f"Incomplete fight in {path}"
    return seals, contacts


def read(path):
    initial = {}
    events, poses, lives = [], {}, {}
    complete = False
    for line in checked_lines(path):
        if line.startswith("FULL "):
            initial = ast.literal_eval(line.split(" ", 2)[2])
        elif line.startswith("POSE "):
            _, species, entity, start, end, clock, pose, pieces = line.split()
            poses[int(entity), int(float(end))] = (species, float(start), int(pieces))
            progress = (float(clock)-float(start))/(float(end)-float(start))
            assert abs(float(pose)-.75*progress) < .05, line
        elif line.startswith("EVENT "):
            event, position = line.rsplit(" ", 1)
            events.append((event, float(position)))
        elif line.startswith("RETURN "):
            _, entity, species, elapsed = line.split()
            lives[int(entity)] = species
        elif line.startswith(("SKY_OK ", "DESERT_OK ")):
            complete = True
    assert complete and len(lives)==len(initial) and len(lives) in (41,45)
    return initial, lives, poses, events


def compare(player, observer):
    a, b = read(player), read(observer)
    assert a[:2] == b[:2], "Different monster IDs or species"
    assert len(a[3]) == len(b[3]) > 0
    worst = 0
    for (event, t), (other, u) in zip(a[3], b[3]):
        assert event == other, (event, other)
        worst = max(worst, abs(t-u))
        tick = int(event.split()[1])
        entity = int(event.split()[3].strip(","))
        if "monster_impact" in event:
            assert a[2][entity,tick] == b[2][entity,tick]
            print(a[2][entity,tick][0], tick, "contact delta ms", round(abs(t-u)*1000, 2))
    assert worst < .05, worst
    print("Both clients agree on initial and replacement lives, impact ticks, targets, FX counts, damage and HP.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--king"]:
        assert king(sys.argv[2]) == king(sys.argv[3]), "Kharoz seals or contacts diverged"
        print("Both clients agree on boss wards, impacts and damage. Clean shutdown.")
    else:
        compare(*sys.argv[1:])
