#!/usr/bin/env python3
"""ShotSpec: portable camera-language contract for white-model previz.

Pure Python; safe to import outside Blender. A shot list is validated here,
resolved into deterministic camera samples, and reused by ``camera_rigs.py``
(inside Blender) and ``whitemodel_multicam.py`` (batch renderer).

Design rule: the same spec drives both the Blender camera and the H3 prompt
fragment, so "camera language" and "prompt language" cannot drift apart.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_FPS = 24.0
DEFAULT_RESOLUTION = (1344, 768)
DEFAULT_LENS_MM = 35.0
SENSOR_WIDTH_MM = 36.0

SUBJECT_HEIGHT_DEFAULT = 1.7

# coverage = how many subject heights fit vertically in the frame.
SHOT_SIZES: dict[str, dict[str, Any]] = {
    "extreme_wide": {"coverage": 8.0, "label": "extreme wide shot"},
    "wide": {"coverage": 4.5, "label": "wide shot"},
    "full": {"coverage": 2.2, "label": "full shot"},
    "medium": {"coverage": 1.5, "label": "medium shot"},
    "medium_close": {"coverage": 0.95, "label": "medium close-up"},
    "close": {"coverage": 0.6, "label": "close-up"},
    "extreme_close": {"coverage": 0.35, "label": "extreme close-up"},
}

# Azimuth 0 = camera on -Y looking at the target (front view for a -Y-facing
# character). Positive azimuth rotates toward +X. Elevation is degrees above
# the target.
ANGLES: dict[str, dict[str, Any]] = {
    "front": {"azimuth": 0.0, "elevation": 8.0, "label": "front view"},
    "three_quarter": {"azimuth": 35.0, "elevation": 10.0, "label": "three-quarter view"},
    "side": {"azimuth": 90.0, "elevation": 8.0, "label": "side view"},
    "back": {"azimuth": 180.0, "elevation": 8.0, "label": "back view"},
    "over_shoulder_l": {"azimuth": -50.0, "elevation": 12.0, "label": "over-the-left-shoulder view"},
    "over_shoulder_r": {"azimuth": 50.0, "elevation": 12.0, "label": "over-the-right-shoulder view"},
    "high": {"azimuth": 25.0, "elevation": 28.0, "label": "high-angle view"},
    "low": {"azimuth": 20.0, "elevation": -12.0, "label": "low-angle view"},
    "overhead": {"azimuth": 0.0, "elevation": 78.0, "label": "overhead view"},
    "dutch": {"azimuth": 30.0, "elevation": 10.0, "roll": 15.0, "label": "dutch angle"},
}

MOVEMENTS: dict[str, dict[str, str]] = {
    "static": {"label": "locked-off camera"},
    "push_in": {"label": "slow dolly in"},
    "pull_out": {"label": "slow dolly out"},
    "pan": {"label": "pan"},
    "tilt": {"label": "tilt"},
    "truck": {"label": "lateral truck"},
    "follow": {"label": "follow the subject"},
    "crane": {"label": "crane move"},
    "orbit": {"label": "arc around the subject"},
    "full_orbit": {"label": "full 360-degree orbit"},
    "handheld": {"label": "subtle handheld drift"},
}


class ShotSpecError(ValueError):
    """Raised when a shot list cannot be validated."""


def parse_resolution(value: Any) -> tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        width, height = int(value[0]), int(value[1])
    elif isinstance(value, str) and "x" in value.lower():
        left, right = value.lower().split("x", 1)
        width, height = int(left), int(right)
    else:
        raise ShotSpecError(f"resolution must be 'WxH' or [w, h], got {value!r}")
    if width <= 0 or height <= 0:
        raise ShotSpecError(f"resolution must be positive, got {width}x{height}")
    return width, height


def _number(value: Any, name: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ShotSpecError(f"{name} must be a number, got {value!r}") from exc


def _point(value: Any, name: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ShotSpecError(f"{name} must be [x, y, z], got {value!r}")
    return tuple(_number(v, name) for v in value)  # type: ignore[return-value]


def _merged(shot: dict[str, Any], defaults: dict[str, Any], key: str, fallback: Any = None) -> Any:
    spec = shot.get("spec") if isinstance(shot.get("spec"), dict) else {}
    if key in shot:
        return shot[key]
    if key in spec:
        return spec[key]
    if key in defaults:
        return defaults[key]
    return fallback


def normalize_shot(shot: dict[str, Any], defaults: dict[str, Any] | None = None) -> dict[str, Any]:
    """Flatten the common shorthand into one canonical dict."""
    defaults = defaults or {}
    sim = _merged(shot, defaults, "shot_size", "medium")
    angle = _merged(shot, defaults, "angle", "three_quarter")
    movement = _merged(shot, defaults, "movement", "static")
    fps = _number(_merged(shot, defaults, "fps", DEFAULT_FPS), "fps")
    resolution = parse_resolution(_merged(shot, defaults, "resolution", DEFAULT_RESOLUTION))
    frames = _merged(shot, defaults, "frames")
    duration = _merged(shot, defaults, "duration_s")
    if frames is None and duration is not None:
        frames = round(_number(duration, "duration_s") * fps)
    frames = int(frames if frames is not None else 120)
    lens = _merged(shot, defaults, "lens_mm")
    fov = _merged(shot, defaults, "fov_deg")
    if lens is None:
        lens = DEFAULT_LENS_MM if fov is None else SENSOR_WIDTH_MM / (2 * math.tan(math.radians(float(fov)) / 2))
    target_point = _merged(shot, defaults, "target_point")
    target_object = _merged(shot, defaults, "target_object")
    path = _merged(shot, defaults, "path")
    return {
        "shot_id": str(shot.get("shot_id") or "").strip(),
        "scene_id": str(shot.get("scene_id") or defaults.get("scene_id") or "").strip(),
        "rig_id": str(shot.get("rig_id") or f"{sim}_{angle}_{movement}"),
        "shot_size": str(sim),
        "angle": str(angle),
        "movement": str(movement),
        "fps": fps,
        "resolution": resolution,
        "frames": frames,
        "duration_s": round(frames / fps, 4) if fps else None,
        "lens_mm": _number(lens, "lens_mm"),
        "fov_deg": None if fov is None else _number(fov, "fov_deg"),
        "roll_deg": _number(_merged(shot, defaults, "roll_deg", ANGLES.get(str(angle), {}).get("roll", 0.0)), "roll_deg"),
        "scene_scale": _number(_merged(shot, defaults, "scene_scale", 1.0), "scene_scale"),
        "distance_m": _merged(shot, defaults, "distance_m"),
        "subject_height": _merged(shot, defaults, "subject_height"),
        "azimuth_deg": _merged(shot, defaults, "azimuth_deg"),
        "elevation_deg": _merged(shot, defaults, "elevation_deg"),
        "movement_amount": _number(_merged(shot, defaults, "movement_amount", 1.0), "movement_amount"),
        "target_object": None if target_object is None else str(target_object),
        "target_point": None if target_point is None else _point(target_point, "target_point"),
        "path": path,
        "follow_target": bool(_merged(shot, defaults, "follow_target", False)),
        "foreground_object": _merged(shot, defaults, "foreground_object"),
        "shoulder_back_m": _merged(shot, defaults, "shoulder_back_m"),
        "shoulder_side_m": _merged(shot, defaults, "shoulder_side_m"),
        "subject": _merged(shot, defaults, "subject"),
        "notes": shot.get("notes"),
    }


def validate_shot(shot: dict[str, Any], defaults: dict[str, Any] | None = None) -> list[str]:
    defaults = defaults or {}
    errors: list[str] = []
    try:
        norm = normalize_shot(shot, defaults)
    except ShotSpecError as exc:
        return [str(exc)]
    if not norm["shot_id"]:
        errors.append("shot_id is required")
    if norm["shot_size"] not in SHOT_SIZES:
        errors.append(f"unknown shot_size {norm['shot_size']!r}; choose from {', '.join(SHOT_SIZES)}")
    if norm["angle"] not in ANGLES:
        errors.append(f"unknown angle {norm['angle']!r}; choose from {', '.join(ANGLES)}")
    if norm["movement"] not in MOVEMENTS:
        errors.append(f"unknown movement {norm['movement']!r}; choose from {', '.join(MOVEMENTS)}")
    if norm["frames"] <= 0:
        errors.append("frames must be > 0 (or duration_s * fps must be > 0)")
    if not (8.0 <= norm["lens_mm"] <= 300.0):
        errors.append("lens_mm must be between 8 and 300")
    if norm["fov_deg"] is not None and not (1.0 < norm["fov_deg"] < 179.0):
        errors.append("fov_deg must be between 1 and 179")
    if norm["distance_m"] is not None and float(norm["distance_m"]) <= 0:
        errors.append("distance_m must be > 0")
    if norm["subject_height"] is not None and float(norm["subject_height"]) <= 0:
        errors.append("subject_height must be > 0")
    if norm["target_object"] is None and norm["target_point"] is None:
        errors.append("one of target_object or target_point is required")
    raw_follow = _merged(shot, defaults, "follow_target", False)
    if not isinstance(raw_follow, bool):
        errors.append("follow_target must be true/false")
    if bool(raw_follow) and norm["target_object"] is None:
        errors.append("follow_target requires target_object")
    if norm["foreground_object"] and norm["angle"] not in ("over_shoulder_l", "over_shoulder_r"):
        errors.append("foreground_object requires angle over_shoulder_l or over_shoulder_r")
    for key in ("shoulder_back_m", "shoulder_side_m"):
        if norm[key] is not None and float(norm[key]) <= 0:
            errors.append(f"{key} must be > 0")
    path = norm["path"]
    if path is not None:
        if not isinstance(path, list) or len(path) < 2:
            errors.append("path must be a list with at least 2 keyframes")
        else:
            last_t = -1.0
            for index, key in enumerate(path):
                if not isinstance(key, dict):
                    errors.append(f"path[{index}] must be an object")
                    continue
                t = _number(key.get("t"), f"path[{index}].t")
                if not (0.0 <= t <= 1.0):
                    errors.append(f"path[{index}].t must be between 0 and 1")
                if t < last_t:
                    errors.append("path t values must be non-decreasing")
                last_t = t
                try:
                    _point(key.get("position"), f"path[{index}].position")
                    _point(key.get("target"), f"path[{index}].target")
                except ShotSpecError as exc:
                    errors.append(str(exc))
    return errors


def _movement_modifiers(movement: str, t: float, amount: float) -> tuple[float, float, float, float]:
    """Return distance_scale, azimuth_add, elevation_add, lateral_truck (metres)."""
    t = min(max(t, 0.0), 1.0)
    if movement == "static":
        return 1.0, 0.0, 0.0, 0.0
    if movement == "push_in":
        return 1.0 - 0.22 * amount * t, 0.0, 0.0, 0.0
    if movement == "pull_out":
        return 1.0 + 0.18 * amount * t, 0.0, 0.0, 0.0
    if movement == "pan":
        return 1.0, 12.0 * amount * (t - 0.5), 0.0, 0.0
    if movement == "tilt":
        return 1.0, 0.0, 14.0 * amount * (t - 0.5), 0.0
    if movement == "truck":
        return 1.0, 0.0, 0.0, 0.45 * amount * (t - 0.5)
    if movement == "follow":
        return 1.0, 0.0, 0.0, 0.45 * amount * (t - 0.5)
    if movement == "crane":
        return 1.0 + 0.08 * amount * t, 0.0, 16.0 * amount * (t - 0.5), 0.0
    if movement == "orbit":
        return 1.0, 32.0 * amount * (t - 0.5), 0.0, 0.0
    if movement == "full_orbit":
        return 1.0, 360.0 * amount * t, 0.0, 0.0
    if movement == "handheld":
        return (
            1.0,
            1.2 * amount * math.sin(2 * math.pi * 2.0 * t),
            0.8 * amount * math.sin(2 * math.pi * 3.0 * t + 0.7),
            0.015 * amount * math.sin(2 * math.pi * 2.5 * t + 1.3),
        )
    return 1.0, 0.0, 0.0, 0.0


def _camera_at(camera: dict[str, Any], t: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Evaluate the camera at normalized time t."""
    target = tuple(camera["target_point"])
    path = camera.get("path")
    if path:
        t = min(max(t, 0.0), 1.0)
        for index in range(len(path) - 1):
            left, right = path[index], path[index + 1]
            t0, t1 = float(left["t"]), float(right["t"])
            if t <= t1 or index == len(path) - 2:
                span = max(t1 - t0, 1e-9)
                u = min(max((t - t0) / span, 0.0), 1.0)
                u = u * u * (3.0 - 2.0 * u)
                p0, p1 = _point(left["position"], "position"), _point(right["position"], "position")
                g0, g1 = _point(left["target"], "target"), _point(right["target"], "target")
                position = tuple(a + (b - a) * u for a, b in zip(p0, p1))
                aim = tuple(a + (b - a) * u for a, b in zip(g0, g1))
                return position, aim  # type: ignore[return-value]
        return _point(path[-1]["position"], "position"), _point(path[-1]["target"], "target")

    amount = float(camera.get("movement_amount", 1.0))
    dist_scale, az_add, el_add, truck = _movement_modifiers(camera["movement"], t, amount)
    distance = float(camera["distance_m"]) * dist_scale
    azimuth = math.radians(float(camera["azimuth_deg"]) + az_add)
    elevation = math.radians(float(camera["elevation_deg"]) + el_add)
    cos_el = math.cos(elevation)
    position = (
        target[0] + distance * cos_el * math.sin(azimuth) + truck * math.cos(azimuth),
        target[1] - distance * cos_el * math.cos(azimuth) + truck * math.sin(azimuth),
        target[2] + distance * math.sin(elevation),
    )
    return position, target


def _distance_for(shot_size: str, subject_height: float, lens_mm: float,
                  resolution: tuple[int, int] | list[int]) -> float:
    """Frame a subject by its height, lens and vertical FOV, not a fixed metre value."""
    sensor_height = SENSOR_WIDTH_MM * float(resolution[1]) / float(resolution[0])
    vertical_fov = 2.0 * math.atan(sensor_height / (2.0 * float(lens_mm)))
    coverage = float(SHOT_SIZES[shot_size]["coverage"])
    return float(subject_height) * coverage / (2.0 * math.tan(vertical_fov / 2.0))


def resolve_shot(shot: dict[str, Any], defaults: dict[str, Any] | None = None) -> dict[str, Any]:
    defaults = defaults or {}
    errors = validate_shot(shot, defaults)
    if errors:
        raise ShotSpecError("; ".join(errors))
    norm = normalize_shot(shot, defaults)
    preset = ANGLES[norm["angle"]]
    azimuth = _number(norm["azimuth_deg"], "azimuth_deg") if norm["azimuth_deg"] is not None else float(preset["azimuth"])
    elevation = _number(norm["elevation_deg"], "elevation_deg") if norm["elevation_deg"] is not None else float(preset["elevation"])
    subject_height = (
        _number(norm["subject_height"], "subject_height")
        if norm["subject_height"] is not None
        else SUBJECT_HEIGHT_DEFAULT
    )
    distance = (
        _number(norm["distance_m"], "distance_m")
        if norm["distance_m"] is not None
        else _distance_for(
            norm["shot_size"],
            subject_height * norm["scene_scale"],
            norm["lens_mm"],
            norm["resolution"],
        )
    )
    if norm["target_point"] is not None:
        target_point = norm["target_point"]
    else:
        # The bpy layer replaces this sentinel with the object's world bounds.
        target_point = (0.0, 0.0, 0.0)
    if norm["fov_deg"] is not None and norm["lens_mm"] == DEFAULT_LENS_MM:
        fov = norm["fov_deg"]
    else:
        fov = math.degrees(2 * math.atan(SENSOR_WIDTH_MM / (2 * norm["lens_mm"])))
    camera = {
        "rig_id": norm["rig_id"],
        "shot_size": norm["shot_size"],
        "angle": norm["angle"],
        "movement": norm["movement"],
        "movement_amount": norm["movement_amount"],
        "azimuth_deg": azimuth,
        "elevation_deg": elevation,
        "distance_m": distance,
        "distance_explicit": norm["distance_m"] is not None,
        "subject_height": subject_height,
        "subject_height_explicit": norm["subject_height"] is not None,
        "lens_mm": norm["lens_mm"],
        "fov_deg": round(fov, 3),
        "roll_deg": norm["roll_deg"],
        "target_object": norm["target_object"],
        "target_point": list(target_point),
        "target_explicit": norm["target_point"] is not None,
        "follow_target": norm["follow_target"],
        "follow_object": None,
        "follow_base_point": None,
        "foreground_object": norm["foreground_object"],
        "shoulder_back_m": norm["shoulder_back_m"],
        "shoulder_side_m": norm["shoulder_side_m"],
        "path": norm["path"],
    }
    samples = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        position, aim = _camera_at(camera, t)
        samples.append(
            {
                "t": t,
                "location": [round(v, 5) for v in position],
                "target": [round(v, 5) for v in aim],
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "shot_id": norm["shot_id"],
        "scene_id": norm["scene_id"],
        "fps": norm["fps"],
        "frames": norm["frames"],
        "duration_s": norm["duration_s"],
        "resolution": list(norm["resolution"]),
        "spec": {
            "shot_size": norm["shot_size"],
            "angle": norm["angle"],
            "movement": norm["movement"],
            "lens_mm": norm["lens_mm"],
            "roll_deg": norm["roll_deg"],
            "subject": norm["subject"],
            "notes": norm["notes"],
        },
        "camera": camera,
        "samples": samples,
    }


def sample_at(plan: dict[str, Any], t: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    return _camera_at(plan["camera"], t)


def with_target(plan: dict[str, Any], target_point: Any,
                subject_height: float | None = None) -> dict[str, Any]:
    """Rebind a resolved plan to a concrete target/height and refresh samples."""
    out = json.loads(json.dumps(plan))
    out["camera"]["target_point"] = list(_point(target_point, "target_point"))
    out["camera"]["target_explicit"] = True
    out["camera"]["follow_object"] = out["camera"].get("target_object")
    out["camera"]["follow_base_point"] = list(out["camera"]["target_point"])
    if subject_height is not None and not out["camera"].get("subject_height_explicit"):
        out["camera"]["subject_height"] = float(subject_height)
        if not out["camera"].get("distance_explicit"):
            out["camera"]["distance_m"] = _distance_for(
                out["camera"]["shot_size"],
                float(subject_height) * float(out["camera"].get("scene_scale", 1.0)),
                out["camera"]["lens_mm"],
                out["resolution"],
            )
    out["samples"] = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        position, aim = _camera_at(out["camera"], t)
        out["samples"].append(
            {
                "t": t,
                "location": [round(v, 5) for v in position],
                "target": [round(v, 5) for v in aim],
            }
        )
    return out


def with_camera_pose(
    plan: dict[str, Any],
    *,
    target_point: Any,
    azimuth_deg: float,
    elevation_deg: float,
    distance_m: float,
    subject_height: float | None = None,
    roll_deg: float | None = None,
    follow_object: str | None = None,
    follow_base_point: Any = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Override a plan with a computed camera pose (used by the OTS rig)."""
    out = json.loads(json.dumps(plan))
    camera = out["camera"]
    camera["target_point"] = list(_point(target_point, "target_point"))
    camera["target_explicit"] = True
    camera["azimuth_deg"] = float(azimuth_deg)
    camera["elevation_deg"] = float(elevation_deg)
    camera["distance_m"] = float(max(distance_m, 0.5))
    camera["distance_explicit"] = True
    if subject_height is not None:
        camera["subject_height"] = float(subject_height)
        camera["subject_height_explicit"] = True
    if roll_deg is not None:
        camera["roll_deg"] = float(roll_deg)
    if follow_object is not None:
        camera["follow_object"] = follow_object
    if follow_base_point is not None:
        camera["follow_base_point"] = list(_point(follow_base_point, "follow_base_point"))
    if extra:
        camera.update(extra)
    out["samples"] = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        position, aim = _camera_at(camera, t)
        out["samples"].append(
            {
                "t": t,
                "location": [round(v, 5) for v in position],
                "target": [round(v, 5) for v in aim],
            }
        )
    return out


def prompt_fragment(plan: dict[str, Any]) -> str:
    spec = plan.get("spec", plan)
    shot_size = spec.get("shot_size", "medium")
    angle = spec.get("angle", "three_quarter")
    movement = spec.get("movement", "static")
    lens = float(spec.get("lens_mm", DEFAULT_LENS_MM))
    parts = [
        SHOT_SIZES.get(shot_size, {}).get("label", shot_size.replace("_", " ")),
        ANGLES.get(angle, {}).get("label", angle.replace("_", " ")),
        f"{lens:g}mm lens",
        MOVEMENTS.get(movement, {}).get("label", movement.replace("_", " ")),
    ]
    subject = spec.get("subject")
    if subject:
        parts.append(f"on {subject}")
    text = ", ".join(parts)
    return text[0].upper() + text[1:] + "."


def load_shot_list(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ShotSpecError(f"cannot read shot list {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise ShotSpecError("shot list root must be an object")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ShotSpecError("shot list must contain a non-empty 'shots' array")
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    for key in ("scene_id", "fps", "resolution", "scene_scale", "target_object", "target_point"):
        if key in data and key not in defaults:
            defaults[key] = data[key]
    seen: set[str] = set()
    all_errors: list[str] = []
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            all_errors.append(f"shots[{index}] must be an object")
            continue
        errors = validate_shot(shot, defaults)
        if errors:
            all_errors.extend(f"shots[{index}]: {error}" for error in errors)
            continue
        shot_id = str(shot.get("shot_id"))
        if shot_id in seen:
            all_errors.append(f"duplicate shot_id {shot_id!r}")
        seen.add(shot_id)
    if all_errors:
        raise ShotSpecError("; ".join(all_errors))
    return data


def _example() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "scene_id": "example_scene",
        "fps": 24,
        "resolution": "1344x768",
        "defaults": {
            "scene_scale": 1.0,
            "lens_mm": 35,
            "target_object": "Hero",
        },
        "shots": [
            {
                "shot_id": "s01",
                "rig_id": "front_medium_static",
                "shot_size": "medium",
                "angle": "front",
                "movement": "static",
                "frames": 120,
            },
            {
                "shot_id": "s02",
                "shot_size": "medium_close",
                "angle": "over_shoulder_r",
                "movement": "push_in",
                "duration_s": 5,
                "lens_mm": 50,
            },
            {
                "shot_id": "s03",
                "shot_size": "wide",
                "angle": "high",
                "movement": "orbit",
                "frames": 120,
                "movement_amount": 0.8,
            },
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", metavar="SHOTS_JSON", help="validate a shot list")
    parser.add_argument("--print-prompt", metavar="SHOTS_JSON", help="print the prompt fragment for each shot")
    parser.add_argument("--shot", help="limit --print-prompt/--json to one shot_id")
    parser.add_argument("--json", metavar="SHOTS_JSON", help="print resolved camera plans")
    parser.add_argument("--example", action="store_true", help="print an example shot list")
    args = parser.parse_args(argv)

    if args.example:
        print(json.dumps(_example(), ensure_ascii=False, indent=2))
        return 0
    if not (args.check or args.print_prompt or args.json):
        parser.error("one of --check, --print-prompt, --json, --example is required")
    path = args.check or args.print_prompt or args.json
    try:
        data = load_shot_list(path)
    except ShotSpecError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    for key in ("scene_id", "fps", "resolution", "scene_scale", "target_object", "target_point"):
        if key in data and key not in defaults:
            defaults[key] = data[key]
    shots = data["shots"]
    if args.shot:
        shots = [shot for shot in shots if str(shot.get("shot_id")) == args.shot]
        if not shots:
            print(f"ERROR: shot {args.shot!r} not found", file=sys.stderr)
            return 2
    plans = [resolve_shot(shot, defaults) for shot in shots]
    if args.json:
        print(json.dumps(plans, ensure_ascii=False, indent=2))
    if args.check:
        print(f"OK: {len(plans)} shot(s)")
    if args.print_prompt:
        for plan in plans:
            print(f"{plan['shot_id']}: {prompt_fragment(plan)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
