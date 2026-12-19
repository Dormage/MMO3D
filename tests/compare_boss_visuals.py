"""Compare two test_boss_visual_pair.gd logs at shared combat ticks."""
import json
import sys
from pathlib import Path


def read(path):
    lines = Path(path).read_text().splitlines()
    def rows(prefix):
        return [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith(prefix+" ")]
    assert any(line.startswith("DONE ") for line in lines), path
    assert not any("SCRIPT ERROR" in line for line in lines), path
    return rows("EVENT"), rows("POSE"), [line.strip() for line in lines if line.startswith("STATUS ")], rows("FIELD") or rows("PRISM")


def compare(left, right):
    events, samples, statuses, vfx = read(left)
    other, observers, peer_status, peer_vfx = read(right)
    assert events == other, "damage or cast event mismatch"
    assert statuses == peer_status, "ward or prison mismatch"
    hits = {e[4]: e[3] for e in events if e[0] in ("monster_impact", "frost_wave")}
    assert hits and any(e[0]=="hurt" for e in events)
    dragon = "azure_dragon" in hits.values()
    frost = "rimefang" in hits.values()
    seraph = "eclipse_seraph" in hits.values()
    ossivar = "ossivar" in hits.values()
    kharoz = "kharoz" in hits.values()
    veyl = "veyl" in hits.values()
    vesperion = "vesperion" in hits.values()
    vorrakh = "vorrakh" in hits.values()
    if "prismarch" in hits.values() or dragon or frost or seraph or ossivar or kharoz or veyl or vorrakh or vesperion:
        for data, poses in ((vfx, samples), (peer_vfx, observers)):
            assert {row[0] for row in data if row[2]} == set(hits), "missing field on impact"
            for row, pose in zip(data, poses, strict=True):
                end, tick, hit, role, count, charge, age, size = row
                big = role == "nova"
                assert (end, tick, role, hit) == tuple(pose[1:5]), ("field and pose disagree", row, pose)
                if frost:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (24 if hit else 0), ("wrong frost eruption", row)
                    assert abs(size - (6.55 if big else 3.35)) < .001, ("wrong frost radius", row)
                    contact = 2. if big else 1.
                    duration = contact + .8
                elif vesperion:
                    assert pose[5] == "Attack" and not big, pose
                    assert count == 6 and abs(size - 6.) < .001, ("wrong choir or radius", row)
                    contact, duration = 64/30, 84/30
                elif vorrakh:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (16 if big else 6), ("wrong volcanic teeth count", row)
                    assert abs(size - (7.68 if big else 1.24)) < .001, ("wrong maw radius", row)
                    contact, duration = (2., 80/30) if big else (46/30, 66/30)
                elif veyl:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (8 if big else 2), ("wrong tithe coin count", row)
                    assert abs(size - (7.68 if big else 1.24)) < .001, ("wrong tithe radius", row)
                    contact, duration = (2., 80/30) if big else (46/30, 66/30)
                elif kharoz:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (12 if big else 0), ("wrong obelisk count", row)
                    assert abs(size - (7.68 if big else 1.15)) < .001, ("wrong sundial radius", row)
                    contact, duration = (2., 80/30) if big else (46/30, 66/30)
                elif ossivar:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (12 if big else 6), ("missing rib vaults", row)
                    assert abs(size - (8.55 if big else 1.17)) < .001, ("wrong ward radius", row)
                    contact, duration = (2.3, 89/30) if big else (50/30, 70/30)
                elif seraph:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    assert count == (12 if big else 3), ("missing summoned swords", row)
                    assert abs(size - (7.53 if big else 1.28)) < .001, ("wrong seal radius", row)
                    contact, duration = (2.4, 92/30) if big else (1.6, 68/30)
                elif dragon:
                    assert pose[5] == ("Nova" if big else "Attack"), pose
                    contact, duration = (2.2, 86/30) if big else (1., 1.8)
                    if hit and age < .06:
                        assert count == (28 if big else 8), ("incomplete lightning", row)
                    if big or not hit:
                        assert abs(size - (7.52 if big else 1.1)) < .001, ("wrong storm radius", row)
                else:
                    assert count == ((28 if hit else 7) if big else 12), "wrong crystal formation"
                    assert abs(size - (6.28 if big else 1.08)) < .001, ("wrong seal radius", row)
                    contact, duration = 1.2, 1.8
                recovery = .8 if frost else min(.68, duration-contact)
                assert 0. <= charge <= 1.
                # The clip and shader are sampled together. The movement client
                # then advances the network clock by up to 1.3 / 60 seconds.
                sampled = end + age*100 if hit else pose[0] + charge*(end-pose[0])
                assert -.001 <= tick - sampled <= 100*1.3/60 + .001, row
                if hit:
                    assert 0 <= age < recovery + .001 and charge == 1.
                else:
                    assert age == -1.
                decay = min(age, .799) if frost else age*(duration-.001-contact)/recovery
                expected_time = contact + decay if hit else contact*charge
                assert abs(pose[6]-expected_time) < .001, ("pose and shader disagree", row, pose)
    errors = []
    for data in (samples, observers):
        assert {p[1] for p in data if p[4]} == set(hits), "unexpected impact"
        assert all(p[5] for p in data), "animation finished early"
    expected = {"prismarch":"faultline_crown", "azure_dragon":"tempest_break",
                "eclipse_seraph":"crown_of_totality", "rimefang":"winters_maw",
                "ossivar":"bone_cathedral", "veyl":"shared_tithe",
                "vorrakh":"eclipse_nova", "kharoz":"eclipse_nova"}
    for boss, special in expected.items():
        if boss in hits.values():
            assert special in hits.values(), special
    for boss, state in {"veyl":"tether","ossivar":"prison","kharoz":"ward","vorrakh":"ward"}.items():
        if boss in hits.values():
            assert sum(state in line for line in statuses)>=3, state
    for end, skill in hits.items():
        for data in (samples, observers):
            poses = [p for p in data if p[1]==end]
            assert any(not p[4] and p[5] for p in poses), (skill,end,"windup")
            assert any(p[4] and p[5] and p[7]>0 for p in poses), (skill,end,"impact")
        before = len(errors)
        for p in samples:
            if p[1]!=end:
                continue
            near = [q for q in observers if q[:2]==p[:2] and abs(q[2]-p[2])<1 and q[4]==p[4]]
            if near:
                q = near[0]
                assert p[3:6]==q[3:6], (p,q)
                errors.append(abs(p[6]-q[6]))
        assert len(errors)>before, (skill,end,"no common samples")
    assert errors and max(errors)<.10
    print(Path(left).name,len(hits),sorted(set(hits.values())),len(statuses),len(errors),round(max(errors)*1000,1))


if __name__ == "__main__":
    for a,b in zip(sys.argv[1::2],sys.argv[2::2],strict=True):
        compare(a,b)
