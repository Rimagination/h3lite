#!/usr/bin/env python3
"""Compare two previz manifests and report which shots need re-rendering.

Pure Python. Use it after a white-model revision: if a shot's camera, proxy SHA
or timing changed, its H3 render is no longer the same motion reference.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CAMERA_TOLERANCES = {
    "lens_mm": 0.25,
    "fov_deg": 0.5,
    "roll_deg": 0.5,
    "distance_m": 0.05,
    "azimuth_deg": 0.5,
    "elevation_deg": 0.5,
}


def _load(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"cannot read manifest {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"manifest root must be an object: {target}")
    return data


def _shot_map(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    shots = manifest.get("shots")
    if not isinstance(shots, list):
        return {}
    return {
        str(shot.get("shot_id")): shot
        for shot in shots
        if isinstance(shot, dict) and shot.get("shot_id") not in (None, "")
    }


def _point(value: Any) -> tuple[float, float, float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    try:
        return tuple(float(item) for item in value)  # type: ignore[return-value]
    except (TypeError, ValueError):
        return None


def _distance(a: Any, b: Any) -> float:
    left, right = _point(a), _point(b)
    if left is None or right is None:
        return 0.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(left, right)))


def _samples_delta(old: dict[str, Any], new: dict[str, Any]) -> tuple[float, float]:
    old_samples = old.get("samples") or (old.get("camera") or {}).get("samples") or []
    new_samples = new.get("samples") or (new.get("camera") or {}).get("samples") or []
    max_location = 0.0
    max_target = 0.0
    for left, right in zip(old_samples, new_samples):
        max_location = max(max_location, _distance(left.get("location"), right.get("location")))
        max_target = max(max_target, _distance(left.get("target"), right.get("target")))
    return max_location, max_target


def _proxy_sha(shot: dict[str, Any]) -> str | None:
    outputs = shot.get("outputs")
    if not isinstance(outputs, dict):
        return None
    for kind in ("proxy", "master"):
        item = outputs.get(kind)
        if isinstance(item, dict) and item.get("sha256"):
            return str(item["sha256"])
    return None


def _spec_payload(shot: dict[str, Any]) -> Any:
    return shot.get("spec")


def compare_shot(old: dict[str, Any], new: dict[str, Any], *, threshold: float) -> dict[str, Any]:
    reasons: list[str] = []
    camera_deltas: dict[str, float] = {}
    old_cam = old.get("camera") if isinstance(old.get("camera"), dict) else {}
    new_cam = new.get("camera") if isinstance(new.get("camera"), dict) else {}
    for key, tolerance in CAMERA_TOLERANCES.items():
        old_value = old_cam.get(key)
        new_value = new_cam.get(key)
        if old_value is None or new_value is None:
            continue
        try:
            delta = abs(float(new_value) - float(old_value))
        except (TypeError, ValueError):
            continue
        camera_deltas[key] = round(delta, 4)
        if delta > tolerance:
            reasons.append(f"{key}: {old_value} -> {new_value}")
    for key in ("frames", "fps"):
        if old.get(key) != new.get(key):
            reasons.append(f"{key}: {old.get(key)} -> {new.get(key)}")
    if old.get("resolution") != new.get("resolution"):
        reasons.append(f"resolution: {old.get('resolution')} -> {new.get('resolution')}")
    if _spec_payload(old) != _spec_payload(new):
        reasons.append("spec changed")
    old_sha, new_sha = _proxy_sha(old), _proxy_sha(new)
    proxy_changed = bool(old_sha and new_sha and old_sha != new_sha)
    if proxy_changed:
        reasons.append("proxy sha changed")
    location_delta, target_delta = _samples_delta(old, new)
    if location_delta > threshold:
        reasons.append(f"camera location delta {location_delta:.3f}m")
    if target_delta > threshold:
        reasons.append(f"target delta {target_delta:.3f}m")
    return {
        "status": "changed" if reasons else "unchanged",
        "reasons": reasons,
        "camera_deltas": camera_deltas,
        "location_delta_max": round(location_delta, 4),
        "target_delta_max": round(target_delta, 4),
        "proxy_changed": proxy_changed,
    }


def compare_manifests(old: dict[str, Any], new: dict[str, Any], *, threshold: float = 0.02) -> dict[str, Any]:
    old_shots = _shot_map(old)
    new_shots = _shot_map(new)
    shots: dict[str, Any] = {}
    changed: list[str] = []
    unchanged: list[str] = []
    for shot_id in sorted(set(old_shots) | set(new_shots)):
        if shot_id not in new_shots:
            shots[shot_id] = {"status": "removed", "reasons": []}
            continue
        if shot_id not in old_shots:
            shots[shot_id] = {"status": "added", "reasons": []}
            continue
        result = compare_shot(old_shots[shot_id], new_shots[shot_id], threshold=threshold)
        shots[shot_id] = result
        if result["status"] == "changed":
            changed.append(shot_id)
        else:
            unchanged.append(shot_id)
    return {
        "old": old.get("scene_id"),
        "new": new.get("scene_id"),
        "changed": changed,
        "unchanged": unchanged,
        "added": [sid for sid, item in shots.items() if item["status"] == "added"],
        "removed": [sid for sid, item in shots.items() if item["status"] == "removed"],
        "shots": shots,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", required=True, help="older previz_manifest.json")
    parser.add_argument("--new", required=True, help="newer previz_manifest.json")
    parser.add_argument("--threshold", type=float, default=0.02, help="camera location/target tolerance in metres")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--fail-on-change", action="store_true", help="exit 2 when any shot changed")
    args = parser.parse_args(argv)
    report = compare_manifests(_load(args.old), _load(args.new), threshold=args.threshold)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for shot_id in report["changed"]:
            item = report["shots"][shot_id]
            print(f"changed: {shot_id}")
            for reason in item["reasons"]:
                print(f"  - {reason}")
        for shot_id in report["added"]:
            print(f"added: {shot_id}")
        for shot_id in report["removed"]:
            print(f"removed: {shot_id}")
        if not report["changed"] and not report["added"] and not report["removed"]:
            print("no changes")
    if args.fail_on_change and (report["changed"] or report["added"] or report["removed"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
