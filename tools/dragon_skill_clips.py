#!/usr/bin/env python3
"""Shared skill-clip authoring for the adult v2 and elemental brood.

The source files do not contain a dedicated breath take.  This module derives one
from the source Attack take: the attack's forward lunge becomes the breath
strike, and the jaw is held open across the strike instead of snapping shut.
The result is a one-shot clip with the same skeleton, slot and root motion rules
as the other dragon actions.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Quaternion, Vector

BREATH_SECONDS = 2.2
BREATH_FPS = 24.0

# Flight transition takes.  The Fly loop is kept intact; these clips only
# provide the ground/air hand-off around it.
TAKEOFF_FRAMES = 43
LAND_FRAMES = 53
TAKEOFF_PRE_SPREAD_SECONDS = 0.30
TAKEOFF_ROOT_START_SECONDS = 0.35
TAKEOFF_ROOT_END_SECONDS = 1.60
TAKEOFF_BODY_START_SECONDS = 0.15
TAKEOFF_BODY_END_SECONDS = 1.00
LAND_ROOT_START_SECONDS = 0.25
LAND_ROOT_END_SECONDS = 1.63
LAND_BODY_END_SECONDS = 1.33
LAND_WING_FOLD_START_SECONDS = 1.50
LAND_WING_FOLD_END_SECONDS = 2.10


def channelbag(action: bpy.types.Action):
    """Return the first channelbag of a slotted/layered action."""
    for layer in action.layers:
        for strip in layer.strips:
            bags = getattr(strip, "channelbags", None)
            if bags:
                return bags[0]
    raise RuntimeError(f"{action.name}: no channelbag found")




def _reset_pose(arm: bpy.types.Object) -> None:
    """Clear pose channels that a source action does not key.

    Idle keys Spine but not Hips; Fly keys Hips but not Spine.  Their missing
    channels must resolve to the rig's rest pose, not to whatever clip happened
    to be evaluated beforehand.
    """
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = (1.0, 1.0, 1.0)


def _sample_action_pose(arm: bpy.types.Object, action: bpy.types.Action, frame: float):
    """Evaluate one action's pose at a (possibly fractional) frame.

    The source Fly loop is 28.8 frames at 24 fps, so transitions must sample
    between authored keys.  The returned rotations are pose-local quaternions.
    """
    ad = arm.animation_data or arm.animation_data_create()
    _reset_pose(arm)
    ad.action = action
    if action.slots:
        ad.action_slot = action.slots[0]
    whole = int(math.floor(frame))
    bpy.context.scene.frame_set(whole, subframe=frame - whole)
    bpy.context.view_layer.update()
    rotations = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}
    root_loc = arm.pose.bones["Root"].location.copy()
    return rotations, root_loc


def _flight_key_times(frames: int, fps: float) -> list[float]:
    return [float(i) / fps for i in range(frames + 1)]


def _takeoff_flight_phase(t: float, fly_length: float, takeoff_seconds: float) -> float:
    if t <= TAKEOFF_PRE_SPREAD_SECONDS:
        return 12.0 / max(fly_length, 1e-6)
    span = max(takeoff_seconds - TAKEOFF_PRE_SPREAD_SECONDS, 1e-6)
    start = 12.0 / max(fly_length, 1e-6)
    advance = 2.0 - start
    return start + advance * (t - TAKEOFF_PRE_SPREAD_SECONDS) / span


def _landing_flight_phase(t: float, fly_length: float, fly_seconds: float) -> float:
    return (t / max(fly_seconds, 1e-6)) % 1.0


def _normalise_pose(arm: bpy.types.Object, pose: dict, root: Vector) -> dict:
    out = {name: q.copy() for name, q in pose.items()}
    return {"rot": out, "root": root.copy()}


def _build_transition_arrays(
    arm: bpy.types.Object,
    idle_pose: dict,
    fly_samples: list[dict],
    times: list[float],
    kind: str,
    fly_root: Vector,
):
    """Return per-bone quaternion arrays and the Root location array."""
    wing_names = {pb.name for pb in arm.pose.bones if pb.name.startswith("Wing_")}
    bone_names = [pb.name for pb in arm.pose.bones]
    rot_arrays: dict[str, list[Quaternion]] = {name: [] for name in bone_names}
    root_values: list[Vector] = []

    prior = {name: None for name in bone_names}
    for i, t in enumerate(times):
        if kind == "takeoff":
            wing_w = _smoothstep(0.0, TAKEOFF_PRE_SPREAD_SECONDS, t)
            body_w = _smoothstep(TAKEOFF_BODY_START_SECONDS, TAKEOFF_BODY_END_SECONDS, t)
            lift = _smoothstep(TAKEOFF_ROOT_START_SECONDS, TAKEOFF_ROOT_END_SECONDS, t)
        else:
            wing_w = 1.0 - _smoothstep(LAND_WING_FOLD_START_SECONDS, LAND_WING_FOLD_END_SECONDS, t)
            body_w = 1.0 - _smoothstep(0.20, LAND_BODY_END_SECONDS, t)
            lift = 1.0 - _smoothstep(LAND_ROOT_START_SECONDS, LAND_ROOT_END_SECONDS, t)
        fly_pose = fly_samples[i]
        for name in bone_names:
            q_idle = idle_pose["rot"][name]
            q_fly = fly_pose["rot"][name].copy()
            if q_fly.dot(q_idle) < 0.0:
                q_fly.negate()
            w = wing_w if name in wing_names else body_w
            q = q_idle.slerp(q_fly, w)
            prev = prior[name]
            if prev is not None and q.dot(prev) < 0.0:
                q.negate()
            prior[name] = q.copy()
            rot_arrays[name].append(q.copy())
        root_values.append(idle_pose["root"].lerp(fly_root, lift))
    return rot_arrays, root_values


def _check_seam(name: str, get_q, arrays: dict[str, list[Quaternion]], root: list[Vector],
                pose: dict, expected_root: Vector) -> None:
    worst = 1.0
    for bone, expected in pose["rot"].items():
        q = arrays[bone][0 if name.endswith("_first") else -1]
        dot = abs(q.dot(expected))
        if dot < worst:
            worst = dot
    root_err = (root[0 if name.endswith("_first") else -1] - expected_root).length
    if worst < 0.99999 or root_err > 1e-4:
        raise RuntimeError(
            f"{name}: pose seam mismatch (quat dot {worst:.6f}, root error {root_err:.6f})"
        )


def _write_transition_clip(
    arm: bpy.types.Object,
    fly_name: str,
    clip_name: str,
    track_name: str,
    times: list[float],
    arrays: dict[str, list[Quaternion]],
    roots: list[Vector],
) -> bpy.types.Action:
    ad = arm.animation_data
    idle = bpy.data.actions.get(arm.animation_data.action.name if arm.animation_data.action else "")
    if idle is None:
        raise RuntimeError("active Idle action missing before writing a transition clip")
    old = bpy.data.actions.get(clip_name)
    if old is not None:
        bpy.data.actions.remove(old)
    clip = bpy.data.actions[fly_name].copy()
    clip.name = clip_name
    clip.use_fake_user = True
    clip["source_clips"] = "Idle+Fly"
    clip["skill"] = "wingstorm_landing" if clip_name.endswith("Land") else "wingstorm_takeoff"
    clip["authored"] = "tools/dragon_skill_clips.py"
    clip["duration_seconds"] = round(times[-1], 4)
    bag = channelbag(clip)
    fps = float(bpy.context.scene.render.fps)
    # Fly does not key Spine; include every deform-bone rotation plus Root
    # location so the transition clips are fully deterministic on their own.
    existing = {(fc.data_path, fc.array_index) for fc in bag.fcurves}
    for pb in arm.pose.bones:
        path = f'pose.bones["{pb.name}"].rotation_quaternion'
        for index in range(4):
            if (path, index) not in existing:
                bag.fcurves.new(path, index=index, group_name=pb.name)
    root_path = 'pose.bones["Root"].location'
    for index in range(3):
        if (root_path, index) not in existing:
            bag.fcurves.new(root_path, index=index, group_name="Root")
    for fc in bag.fcurves:
        fc.keyframe_points.clear()
        if fc.data_path.endswith(".rotation_quaternion"):
            bone = fc.data_path.split('"', 2)[1]
            vals = [q[fc.array_index] for q in arrays[bone]]
        elif fc.data_path == 'pose.bones["Root"].location':
            vals = [v[fc.array_index] for v in roots]
        else:
            raise RuntimeError(f"{clip_name}: unexpected fcurve {fc.data_path}")
        for t, value in zip(times, vals):
            fc.keyframe_points.insert(t * fps, value, options={"FAST"})
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()
    ensure_nla_track(arm, clip, track_name)
    return clip


def _sample_quaternion(curves: list, frame: float) -> Quaternion:
    if len(curves) != 4:
        raise RuntimeError("expected four quaternion F-curves")
    q = Quaternion([float(fc.evaluate(frame)) for fc in sorted(curves, key=lambda f: f.array_index)])
    if q.magnitude < 1e-8:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return q.normalized()


def _set_key(fc, x: float, y: float) -> None:
    for kp in fc.keyframe_points:
        if abs(kp.co.x - x) < 1e-4:
            kp.co.y = y
            kp.handle_left.y = y
            kp.handle_right.y = y
            return
    raise RuntimeError(f"key at {x} not found on {fc.data_path}")


def _fcurve(curves: list, index: int):
    for fc in curves:
        if fc.array_index == index:
            return fc
    raise RuntimeError(f"quaternion component {index} missing")


def ensure_breath_action(
    arm: bpy.types.Object,
    source_name: str,
    clip_name: str,
    seconds: float = BREATH_SECONDS,
    jaw_source_fraction: float = 0.24,
) -> bpy.types.Action:
    """Create (or replace) a breath clip derived from an Attack action.

    ``jaw_source_fraction`` is where in the source Attack the jaw is most open
    (roughly the wind-up peak).  That pose is slerped into the jaw across the
    wind-up/hold and released toward the end of the take.  The armature's active
    action is left on Idle by the caller.
    """
    source = bpy.data.actions.get(source_name)
    if source is None:
        raise RuntimeError(f"source action {source_name!r} not found")
    if clip_name in bpy.data.actions:
        # Caller is expected to have moved the rig off this clip.  Remove the old
        # take so repeated authoring is deterministic.
        old = bpy.data.actions[clip_name]
        bpy.data.actions.remove(old)

    source_bag = channelbag(source)
    fps = float(bpy.context.scene.render.fps)
    src_frames = float(source.frame_range[1] - source.frame_range[0])
    target_frames = seconds * fps
    factor = target_frames / max(src_frames, 1e-6)

    jaw_path = 'pose.bones["Jaw"].rotation_quaternion'
    source_jaw = [fc for fc in source_bag.fcurves if fc.data_path == jaw_path]
    if len(source_jaw) != 4:
        raise RuntimeError(f"{source_name}: expected four Jaw quaternion curves, found {len(source_jaw)}")
    target_jaw = _sample_quaternion(source_jaw, source.frame_range[0] + src_frames * jaw_source_fraction)

    clip = source.copy()
    clip.name = clip_name
    clip.use_fake_user = True
    clip["source_clip"] = source_name
    clip["skill"] = "breath"
    clip["duration_seconds"] = seconds
    clip["authored"] = "tools/dragon_skill_clips.py"

    bag = channelbag(clip)
    # Time-stretch the take.  Dense per-frame source keys keep this close to a
    # true slow-motion curve rather than a few interpolated poses.
    for fc in bag.fcurves:
        for kp in fc.keyframe_points:
            kp.co.x *= factor
            kp.handle_left.x *= factor
            kp.handle_right.x *= factor

    clip_jaw = [fc for fc in bag.fcurves if fc.data_path == jaw_path]
    if len(clip_jaw) != 4:
        raise RuntimeError(f"{clip_name}: copied take lost its Jaw curves")
    clip_jaw.sort(key=lambda f: f.array_index)
    times = sorted({float(kp.co.x) for kp in clip_jaw[0].keyframe_points})
    for frame in times:
        p = frame / max(target_frames, 1e-6)
        # Open over the wind-up, hold through the strike, close in recovery.
        weight = _smoothstep(0.08, 0.24, p) * (1.0 - _smoothstep(0.73, 0.91, p))
        if weight <= 0.0:
            continue
        current = _sample_quaternion(clip_jaw, frame)
        q = current.slerp(target_jaw, weight)
        for i in range(4):
            _set_key(_fcurve(clip_jaw, i), frame, q[i])

    # The derived action should be a clean one-shot from rest to rest.
    if abs(_sample_quaternion(clip_jaw, 0.0).w) < 0.999:
        raise RuntimeError(f"{clip_name}: jaw does not start at rest")
    if abs(_sample_quaternion(clip_jaw, target_frames).w) < 0.999:
        raise RuntimeError(f"{clip_name}: jaw does not end at rest")
    ensure_nla_track(arm, clip, "Breath")
    print(
        "BREATH_CLIP", clip.name, "source", source_name,
        "frames", round(target_frames, 2), "seconds", seconds,
        "jaw_peak_degrees", round(math.degrees(target_jaw.to_euler().x), 2),
        flush=True,
    )
    return clip




def ensure_flight_actions(
    arm: bpy.types.Object,
    idle_name: str,
    fly_name: str,
    takeoff_name: str,
    land_name: str,
) -> tuple[bpy.types.Action, bpy.types.Action]:
    """Create ground -> Fly and Fly -> ground transitions for one rig.

    Takeoff starts in the Idle pose, spreads the wings, pounds two wingbeats and
    lifts the Root to the Fly loop's first-frame altitude.  Land starts at that
    same Fly frame, holds a short flare, descends while the legs unfold, then
    settles the wings back into Idle.  Both clips use the existing rig actions;
    the Fly loop itself is not modified.
    """
    scene = bpy.context.scene
    fps = float(scene.render.fps)
    if abs(fps - 24.0) > 1e-4:
        raise RuntimeError(f"{arm.name}: flight clips expect 24 fps, scene is {fps}")
    idle = bpy.data.actions.get(idle_name)
    fly = bpy.data.actions.get(fly_name)
    if idle is None or fly is None:
        raise RuntimeError(f"{arm.name}: missing {idle_name}/{fly_name}")

    idle_rot, idle_root = _sample_action_pose(arm, idle, float(idle.frame_range[0]))
    fly_rot0, fly_root = _sample_action_pose(arm, fly, float(fly.frame_range[0]))
    idle_pose = _normalise_pose(arm, idle_rot, idle_root)
    fly_start = float(fly.frame_range[0])
    fly_len = float(fly.frame_range[1] - fly.frame_range[0])
    fly_seconds = fly_len / fps
    takeoff_seconds = TAKEOFF_FRAMES / fps
    land_seconds = LAND_FRAMES / fps

    # Sample the Fly pose at every transition frame before replacing anything.
    takeoff_times = _flight_key_times(TAKEOFF_FRAMES, fps)
    takeoff_fly = []
    for t in takeoff_times:
        phase = _takeoff_flight_phase(t, fly_len, takeoff_seconds)
        frame = fly_start + (phase % 1.0) * fly_len
        rot, _root = _sample_action_pose(arm, fly, frame)
        takeoff_fly.append(_normalise_pose(arm, rot, _root))
    land_times = _flight_key_times(LAND_FRAMES, fps)
    land_fly = []
    for t in land_times:
        phase = _landing_flight_phase(t, fly_len, fly_seconds)
        frame = fly_start + (phase % 1.0) * fly_len
        rot, _root = _sample_action_pose(arm, fly, frame)
        land_fly.append(_normalise_pose(arm, rot, _root))

    takeoff_rot, takeoff_roots = _build_transition_arrays(
        arm, idle_pose, takeoff_fly, takeoff_times, "takeoff", fly_root)
    land_rot, land_roots = _build_transition_arrays(
        arm, idle_pose, land_fly, land_times, "landing", fly_root)

    # Verify the hand-off points before writing.  These checks catch a stale Fly
    # action or a bad phase wrap immediately.
    _check_seam(takeoff_name + "_first", None, takeoff_rot, takeoff_roots, idle_pose, idle_root)
    _check_seam(takeoff_name + "_last", None, takeoff_rot, takeoff_roots,
                {"rot": fly_rot0}, fly_root)
    _check_seam(land_name + "_first", None, land_rot, land_roots, {"rot": fly_rot0}, fly_root)
    _check_seam(land_name + "_last", None, land_rot, land_roots, idle_pose, idle_root)

    assign_idle(arm, idle_name)
    takeoff = _write_transition_clip(
        arm, fly_name, takeoff_name, "Takeoff", takeoff_times, takeoff_rot, takeoff_roots)
    land = _write_transition_clip(
        arm, fly_name, land_name, "Land", land_times, land_rot, land_roots)
    assign_idle(arm, idle_name)
    _reset_pose(arm)
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    print(
        "FLIGHT_CLIPS", arm.name,
        takeoff.name, f"{takeoff_seconds:.3f}s",
        land.name, f"{land_seconds:.3f}s",
        "fly_seam", f"{fly_seconds:.3f}s",
        flush=True,
    )
    return takeoff, land


def ensure_nla_track(arm: bpy.types.Object, action: bpy.types.Action, track_name: str = "Breath") -> None:
    """Give the derived action an NLA strip like the source takes.

    The existing source clips are exported through muted NLA tracks as well as
    their action slots.  Keeping the same shape makes glTF ACTIONS export pick up
    the new Breath take.
    """
    ad = arm.animation_data or arm.animation_data_create()
    for track in list(ad.nla_tracks):
        if track.name == track_name:
            ad.nla_tracks.remove(track)
    track = ad.nla_tracks.new()
    track.name = track_name
    track.mute = True
    strip = track.strips.new(track_name, 1, action)
    strip.name = track_name
    start = float(action.frame_range[0])
    end = float(action.frame_range[1])
    strip.action_frame_start = start
    strip.action_frame_end = end
    strip.frame_start = 1.0
    strip.frame_end = 1.0 + (end - start)
    if action.slots:
        strip.action_slot = action.slots[0]


def _smoothstep(a: float, b: float, x: float) -> float:
    if b == a:
        return 1.0 if x >= b else 0.0
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def assign_idle(arm: bpy.types.Object, idle_name: str) -> None:
    ad = arm.animation_data
    if ad is None:
        ad = arm.animation_data_create()
    idle = bpy.data.actions.get(idle_name)
    if idle is None:
        raise RuntimeError(f"{idle_name}: idle action not found")
    ad.action = idle
    if idle.slots:
        ad.action_slot = idle.slots[0]
    bpy.context.scene.frame_set(0)
