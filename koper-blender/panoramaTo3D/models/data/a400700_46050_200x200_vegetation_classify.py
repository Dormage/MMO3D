"""Classification of the lidar vegetation candidates of area a400700_46050_200x200 (Titov trg, Koper old town).

Written by reading the contact sheets of tools.vegfind (out/a400700_46050_200x200_vegetation/find/, numbers = the
candidate numbers "#n" there; find_deck/ for the trees on the garage-roof square, measured with --keep-footprints).
Run once to freeze the seeds the model uses:

    uv run python -m models.data.a400700_46050_200x200_vegetation_classify

-> models/data/a400700_46050_200x200_vegetation.json (accepted seeds with label, rejected candidates with reason).
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIND = ROOT / "out" / "a400700_46050_200x200_vegetation"

# label: (candidate numbers, evidence). Labels are the species keys of models/a400700_46050_200x200_vegetation.py.
ACCEPT = {
    "young_lime": ([0, 100, 101, 104, 106, 107, 127, 130, 134, 143, 154, 156],
                   "new square on the garage roof (NW): young planted trees in the amoeba and round planters, 2024 panoramas "
                   "(BBXe74, 8ALpMs area); in 2014 the plot was a weedy building site, so the 2013/2014 photos are not used"),
    "broadleaf_big": ([28, 21, 319], "two big round deciduous crowns by the new square (NW), 2014 + 2024 photos; leafless in the lidar"),
    "palm": ([105, 324, 125], "two fan palms (Trachycarpus) in front of a white house (NW), 2024 photos (klpAZv, BFW2wu)"),
    "olive": ([144, 163, 133, 152, 138, 166, 161, 150, 135, 155, 320, 129, 164, 102],
              "olive grove in the lawn by the copper-roofed building (N), gnarled trunks, silver-green heads; 2013/2014 photos, "
              "partly 2024; evergreen and full in the lidar"),
    "cedar_ne": ([57, 50, 47, 43, 42, 44, 84, 93], "big cedars (tiered flat sprays) at the NE parking, 2024 photos (Wg4Vtq, UrDtl2)"),
    "ailanthus": ([65, 66, 71, 69, 56, 62, 301, 68],
                  "overgrown garden thicket (NW edge): tall open trees with orange-red seed clusters (tree of heaven) and dark "
                  "masses, 2014 photos only"),
    "fig": ([90, 94, 121, 99], "courtyard tree with big lobed leaves (fig-like) behind the wall (N), 2024 photo BBXe74"),
    "broadleaf_small": ([167, 110, 80, 140, 132, 225, 162, 242, 115, 109, 123, 83, 149, 178, 160, 124, 111, 128, 95, 159, 165,
                         116, 108, 171, 147, 168],
                        "courtyard and garden trees no panorama sees (walls): lidar only, form inferred"),
    "magnolia": ([53, 31, 40, 26, 29, 36], "dense dark evergreen crowns with big glossy leaves at the E parking (2024 photos "
                                         "S4l2RO, gPLMPH): evergreen magnolia most likely"),
    "celtis": ([126, 137, 131, 136, 281, 157], "small dense broadleaf trees in the bed at the E parking edge, 2024 photos"),
    "conifer_court": ([172, 247, 63, 46, 92, 112, 230, 55, 79, 35, 103, 118],
                      "tiered conifers in the closed courtyard between the red building and the white hall (W of the square): "
                      "one 2014 photo over the awnings (VvJZjY), otherwise lidar (layered, pyramidal, full in March)"),
    "cypress": ([7, 2, 17, 14, 9], "Italian cypresses along the S side of the cathedral, 2024 photos"),
    "cedar_se": ([5, 6, 3, 12, 1, 4, 51, 15, 82, 33, 8, 77, 98], "tall cedars (drooping tips, tiered) of the garden SE of the "
                                                                 "cathedral, 2024 photos"),
    "stone_pine": ([60, 22, 23], "umbrella crowns at 12-14 m in the same garden, 2024 photos (WPoTIQ, T13-u1)"),
    "holm_oak": ([49, 61, 39, 24, 211, 27, 30, 32, 19, 20, 18, 38, 64, 52, 54, 58],
                 "holm-oak row and grove along the street E of the garden, 2024 photos (_XOzdi, T13-u1, E9bejm)"),
    "garden_broadleaf": ([87, 48, 45, 221, 114, 158, 88, 213, 75, 72, 81, 210],
                         "garden trees behind the pink walls (SW): deciduous open crowns over the walls in 2014 photos, "
                         "sparse in the March lidar"),
    "lime_big": ([13, 11, 10, 198], "three big deciduous trees on the SW square, 2014/2020 photos (dense round crowns); "
                                    "leafless branch skeletons in the lidar"),
    "broadleaf_square": ([16, 217], "big round tree over the cafe terrace (SW of the square), 2014/2020 photos"),
    "evergreen_garden": ([113, 91, 119, 122, 97, 76, 117, 67, 78, 34, 86, 73, 25, 37, 59, 41, 70, 74, 89],
                         "dark round evergreen crowns (holm-oak-like) in the gardens S of the garden wall (SE), 2024 photos over "
                         "the wall (jupqm)"),
}

REJECT = {
    "lamp post (tall, thin, grey; seen in the photos)": [322, 291, 303, 312, 278],
    "flags / flagpoles on facades": [257, 85, 261],
    "wire, bird or single stray returns": [327, 326],
    "structure: wall top, roof edge, awning, gate roof, pergola, loggia, eaves (non-green, sparse)": [
        298, 274, 145, 272, 304, 120, 240, 253, 252, 248, 251, 250, 246, 148, 231, 218, 224, 223, 209, 185, 187, 184, 179],
    "crown overhang of a neighbouring tree (counted there)": [96],
}
# plants that are not trees, from candidates (models file adds them as shrubs / beds / climbers)
NOT_TREES = {
    "shrub": [328, 331, 316, 315, 201, 186, 199, 302, 299, 170],
    "scrub bed": [290],
    "climber on wall": [151, 169, 141, 146, 139, 142, 153],
}


def main():
    cands = {c["n"]: c for c in json.loads((FIND / "find" / "candidates.json").read_text())}
    deck = {c["n"]: c for c in json.loads((FIND / "find_deck" / "candidates.json").read_text())
            if c["src"] == "3dkp"}
    seen = {}
    seeds = []
    for label, (ns, why) in ACCEPT.items():
        for n in ns:
            c = cands[n] if cands[n]["m"] is not None else deck.get(n, cands[n])
            assert n not in seen, (n, label, seen.get(n))
            seen[n] = label
            m = c["m"]
            if m is None:  # no points of its own (inside a neighbour's crown): keep as a hint for the merge
                seeds.append({"n": n, "id": c["id"], "label": label, "xy": c["xy"], "h98": None, "src": c["src"]})
                continue
            seeds.append({"n": n, "id": c["id"], "label": label, "xy": m["trunk_xy"], "crown_centre": m["crown_centre"],
                          "h98": m["h98"], "crown_base_lidar": m["crown_base_lidar"], "width": [m["width_a"], m["width_b"]],
                          "ndvi": m["ndvi_med"], "src": c["src"], "deck": n in deck and cands[n]["m"] is None,
                          "evergreen_3dkp": c.get("3dkp", {}).get("evergreen")})
    rejected = []
    for why, ns in REJECT.items():
        for n in ns:
            assert n not in seen, (n, why)
            seen[n] = "reject"
            rejected.append({"n": n, "id": cands[n]["id"], "src": cands[n]["src"], "reason": why, "xy": cands[n]["xy"]})
    other = []
    for kind, ns in NOT_TREES.items():
        for n in ns:
            assert n not in seen, (n, kind)
            seen[n] = kind
            c = cands[n]
            other.append({"n": n, "id": c["id"], "src": c["src"], "kind": kind, "xy": c["m"]["trunk_xy"], "h98": c["m"]["h98"],
                          "width": [c["m"]["width_a"], c["m"]["width_b"]]})
    outside = [c for c in cands.values() if not c["in_area"] and "filtered" not in c and c["n"] not in seen]
    unreviewed = [c["n"] for c in cands.values() if c["in_area"] and "filtered" not in c and c["n"] not in seen
                  and (c["m"] is not None or c["src"] == "3dkp")]
    filtered = [c for c in cands.values() if "filtered" in c]
    out = {"area": "a400700_46050_200x200", "evidence": {k: v[1] for k, v in ACCEPT.items()}, "seeds": seeds, "rejected": rejected,
           "other_plants": other,
           "outside_area": [{"n": c["n"], "id": c["id"], "src": c["src"], "xy": c["xy"]} for c in outside],
           "filtered_blobs": len(filtered), "unreviewed": unreviewed,
           "counts": {"candidates": len(cands), "3dkp": sum(c["src"] == "3dkp" for c in cands.values()),
                      "chm_blobs": sum(c["src"] == "chm" for c in cands.values())}}
    (ROOT / "models" / "data" / "a400700_46050_200x200_vegetation.json").write_text(json.dumps(out, indent=1))
    print(f"{len(seeds)} seeds, {len(rejected)} rejected, {len(other)} other plants, {len(outside)} outside, unreviewed {unreviewed}")
    k3 = [c for c in cands.values() if c["src"] == "3dkp"]
    print("3dkp:", {lab: sum(1 for c in k3 if seen.get(c["n"]) == lab) for lab in set(seen.values())},
          "outside", sum(1 for c in k3 if c["n"] not in seen))


if __name__ == "__main__":
    main()
