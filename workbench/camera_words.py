#!/usr/bin/env python3
"""Turn a previz_manifest shot into one precise English camera phrase.

The manifest already knows the lens, distance, azimuth, elevation, movement and
duration. This script says them the way a camera report would, so the H3 prompt
can carry measured facts instead of adjectives that drift between takes.

The vocabulary is H3lite's own (work/gallery_repo/*/skills/h3-whitemodel/scripts/shot_spec.py).

Usage:
  python -I camera_words.py --manifest projects/x/previz/previz_manifest.json
  python -I camera_words.py --manifest ... --shot s02
  python -I camera_words.py --manifest ... --shot s01 --json
  python -I camera_words.py --manifest ... --shot s01 --block
  python -I camera_words.py --manifest ... --shot s01 --no-owns-camera

No third-party dependencies.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

SHOT_SIZES = {
    "extreme_wide": "extreme wide shot",
    "wide": "wide shot",
    "full": "full shot",
    "medium": "medium shot",
    "medium_close": "medium close-up",
    "close": "close-up",
    "extreme_close": "extreme close-up",
}

ANGLES = {
    "front": "front view",
    "three_quarter": "three-quarter view",
    "side": "side view",
    "back": "back view",
    "over_shoulder_l": "over-the-left-shoulder view",
    "over_shoulder_r": "over-the-right-shoulder view",
    "high": "high-angle view",
    "low": "low-angle view",
    "overhead": "overhead view",
    "dutch": "dutch angle",
}

MOVEMENT_KEYS = (
    "static", "push_in", "pull_out", "pan", "tilt", "truck", "follow",
    "crane", "orbit", "full_orbit", "handheld",
)

# movement_amount semantics, from shot_spec.py _movement_modifiers().
AMOUNT_TEXT = {
    "push_in": lambda a: f", ending about {22 * a:.0f}% closer",
    "pull_out": lambda a: f", ending about {18 * a:.0f}% farther back",
    "pan": lambda a: f"about {12 * a:.0f} degrees",
    "tilt": lambda a: f"about {14 * a:.0f} degrees",
    "truck": lambda a: f"about {0.45 * a:.2f} m to the side",
    "follow": lambda a: f"about {0.45 * a:.2f} m laterally",
    "crane": lambda a: f"about {16 * a:.0f} degrees vertically",
    "orbit": lambda a: f"about {32 * a:.0f} degrees around the subject",
    "full_orbit": lambda a: f"about {360 * a:.0f} degrees around the subject",
    "handheld": lambda a: "",
}

# The verb each movement reads as in a sentence.
MOVE_VERB = {
    "push_in": "dollies in",
    "pull_out": "pulls out",
    "pan": "pans",
    "tilt": "tilts",
    "truck": "trucks",
    "follow": "follows the subject",
    "crane": "cranes",
    "orbit": "arcs",
    "full_orbit": "orbits",
    "handheld": "holds",
}


def body_height_word(target_h: float | None, subject_h: float | None) -> str:
    """Say where the lens aims in body terms, with the number in brackets."""
    if target_h is None:
        return ""
    if subject_h and subject_h > 0.5:
        ratio = target_h / subject_h
        if ratio < 0.25:
            part = "ankle height"
        elif ratio < 0.45:
            part = "waist height"
        elif ratio < 0.65:
            part = "chest height"
        elif ratio < 0.85:
            part = "shoulder height"
        else:
            part = "face height"
        return f"aimed at {part} ({target_h:.2f} m above the floor)"
    return f"aimed at {target_h:.2f} m above the floor"


def num(value, default=None):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def lens_word(mm: float | None) -> str:
    if mm is None or mm <= 0:
        return ""
    if mm < 35:
        return "wide"
    if mm <= 50:
        return "normal"
    return "long"


def angle_from_azimuth(az: float | None) -> str:
    if az is None:
        return ""
    a = ((az % 360) + 360) % 360
    if a <= 22.5 or a >= 337.5:
        return "front view"
    if 22.5 < a < 67.5:
        return "three-quarter view"
    if 67.5 <= a <= 112.5:
        return "side view"
    if 112.5 < a < 157.5:
        return "back three-quarter view"
    return "back view"


def pick_shot(data: dict, selector: str | None) -> dict:
    shots = data.get("shots") or []
    if not shots:
        raise SystemExit("ERROR: manifest has no shots")
    if not selector:
        return shots[0]
    for shot in shots:
        if str(shot.get("shot_id")) == selector:
            return shot
    if selector.isdigit():
        index = int(selector)
        if 0 <= index < len(shots):
            return shots[index]
    raise SystemExit(f"ERROR: shot {selector!r} not found; have "
                     + ", ".join(str(s.get('shot_id')) for s in shots))


def camera_block(shot: dict) -> dict:
    cam = shot.get("camera") or {}
    spec = shot.get("spec") or {}
    merged = {**spec, **{k: v for k, v in cam.items() if v is not None}}
    return merged


def describe(shot: dict, fps_fallback: float = 24.0) -> dict:
    cam = camera_block(shot)
    fps = num(shot.get("fps"), num(shot.get("base_fps"), fps_fallback)) or fps_fallback
    frames = num(shot.get("frames"))
    duration = num(shot.get("duration_s"))
    if duration is None and frames is not None:
        duration = frames / fps

    shot_size = str(cam.get("shot_size") or "")
    angle_key = str(cam.get("angle") or "")
    movement = str(cam.get("movement") or "static")
    amount = num(cam.get("movement_amount"), 1.0) or 1.0
    lens = num(cam.get("lens_mm"), num(cam.get("lens")))
    elevation = num(cam.get("elevation_deg"))
    azimuth = num(cam.get("azimuth_deg"))
    distance = num(cam.get("distance_m"))
    target = cam.get("target_point")
    target_height = num(target[2]) if isinstance(target, (list, tuple)) and len(target) == 3 else None
    subject_height = num(cam.get("subject_height"))
    follow = bool(cam.get("follow_target"))
    target_name = cam.get("target_object") or cam.get("follow_object")

    # Distance can be missing on hand-built shots; derive it from the first sample.
    if distance is None:
        samples = shot.get("samples") or []
        if samples:
            first = samples[0]
            loc, tgt = first.get("location"), first.get("target")
            if isinstance(loc, list) and isinstance(tgt, list) and len(loc) == len(tgt) == 3:
                distance = math.dist(loc, tgt)

    # Height above the floor: target height is the aim point; it says "chest
    # height" better than the camera's own elevation for a standing subject.
    level = ""
    if elevation is not None:
        if elevation <= -10:
            level = "looking up from a low angle"
        elif elevation >= 45:
            level = "looking down from a high angle"
        elif elevation >= 20:
            level = "looking slightly down"
        elif elevation <= -2:
            level = "looking slightly up"
        else:
            level = "looking level at the subject"

    size_text = SHOT_SIZES.get(shot_size, shot_size.replace("_", " ") or "medium shot")
    angle_text = ANGLES.get(angle_key) or angle_from_azimuth(azimuth) or "three-quarter view"
    lens_text = f"{lens:.0f} mm" if lens else ""
    lens_kind = lens_word(lens)

    where = []
    if distance is not None:
        where.append(f"{distance:.1f} m from the {target_name}" if target_name else f"{distance:.1f} m from the subject")
    height_text = body_height_word(target_height, subject_height)
    if height_text:
        where.append(height_text)
    if level:
        where.append(level)

    hold_text = f", holding the {target_name} in frame" if follow and target_name else ""
    time_text = f"{duration:.1f} s" if duration else ""
    if movement == "static":
        short_move = f"the camera is locked off{hold_text}"
        long_move = f"the camera is locked off{f' for {time_text}' if time_text else ''}{hold_text}"
    else:
        verb = MOVE_VERB.get(movement, "moves")
        amount_text = AMOUNT_TEXT.get(movement, lambda a: "")(amount)
        if amount_text.startswith(","):
            move_text = f"{verb}{amount_text}"
        elif amount_text:
            move_text = f"{verb} {amount_text}"
        else:
            move_text = verb
        short_move = f"the camera {move_text}{hold_text}"
        long_move = f"the camera {move_text}{f' over {time_text}' if time_text else ''}{hold_text}"

    head = f"a {lens_text} {size_text}" if lens_text else f"a {size_text}"
    if angle_text:
        head += f" in {angle_text}"
    head_where = head
    if where:
        head_where += ", " + ", ".join(where)
    sentence_short = f"{head_where}; {short_move}."
    sentence = f"{head_where}; {long_move}."

    return {
        "shot_id": shot.get("shot_id"),
        "shot_size": shot_size or None,
        "angle": angle_key or None,
        "movement": movement,
        "movement_amount": amount,
        "lens_mm": lens,
        "lens_kind": lens_kind or None,
        "distance_m": round(distance, 3) if distance is not None else None,
        "elevation_deg": elevation,
        "azimuth_deg": azimuth,
        "target_height_m": round(target_height, 3) if target_height is not None else None,
        "subject_height_m": subject_height,
        "follow_target": follow,
        "target": target_name,
        "duration_s": round(duration, 3) if duration is not None else None,
        "fps": fps,
        "frames": int(frames) if frames is not None else None,
        "phrase": sentence,
        "phrase_short": sentence_short,
    }


def describe_manifest(path: str | Path, selector: str | None = None) -> dict:
    """Load a previz manifest and describe one shot (first by default)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        shot = pick_shot(data, selector or None)
    except (OSError, json.JSONDecodeError, SystemExit) as exc:
        raise ValueError(f"cannot describe previz manifest {path}: {exc}") from exc
    return describe(shot, num(data.get("fps"), 24.0) or 24.0)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Describe a previz shot's camera in one precise phrase.")
    ap.add_argument("--manifest", required=True, help="previz_manifest.json")
    ap.add_argument("--shot", default="", help="shot_id or zero-based index (default first)")
    ap.add_argument("--json", action="store_true", help="print the facts as JSON")
    ap.add_argument("--block", action="store_true", help="print a CAMERA: line ready for a prompt")
    ap.add_argument("--no-owns-camera", action="store_true",
                    help="with --block, write the measured move instead of 'follow the reference clip'")
    ap.add_argument("--title", default="", help="with --block, optional SHOT: line title")
    ap.add_argument("--aspect", default="", help="with --block, optional aspect (e.g. 16:9)")
    args = ap.parse_args(argv)

    path = Path(args.manifest).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    shot = pick_shot(data, args.shot or None)
    facts = describe(shot, num(data.get("fps"), 24.0) or 24.0)

    if args.json:
        print(json.dumps(facts, ensure_ascii=False, indent=2))
        return 0

    if args.block:
        duration = facts["duration_s"] or 0.0
        title = args.title or str(facts["shot_id"] or "shot")
        aspect = f", {args.aspect}" if args.aspect else ""
        lines = [f"SHOT: {title}, {duration:.2f} s{aspect}"]
        if facts["lens_mm"]:
            lines.append(f"LENS: {facts['lens_mm']:.0f} mm, {facts['lens_kind']} lens")
        if args.no_owns_camera:
            lines.append(f"CAMERA: {facts['phrase']}")
        else:
            lines.append("CAMERA: follow the reference clip's framing and camera motion exactly")
            lines.append(f"CAMERA FACTS: {facts['phrase']}")
        print("\n".join(lines))
        return 0

    print(facts["phrase"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(__import__("sys").argv[1:]))
