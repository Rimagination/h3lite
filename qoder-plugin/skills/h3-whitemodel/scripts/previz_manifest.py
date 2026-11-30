#!/usr/bin/env python3
"""Build and verify the per-shot previz manifest.

Pure Python; safe outside Blender. The manifest is the handoff contract between
``h3-whitemodel`` and downstream generation: shot identity, camera parameters,
output files, SHA-256, and media specs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_PROXY = {"fps": 12, "width": 864, "height": 480}


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_ffprobe(explicit: str | None = None) -> str | None:
    if explicit:
        return explicit
    env_value = os.environ.get("H3LITE_FFPROBE")
    if env_value and Path(env_value).is_file():
        return env_value
    found = shutil.which("ffprobe")
    if found:
        return found
    for candidate in (
        Path("E:/MiniMax-H3/ComfyUI/ffprobe.exe"),
        Path.home() / "ComfyUI" / "ffprobe.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def probe_media(path: str | Path, ffprobe: str | None = None) -> dict[str, Any] | None:
    executable = find_ffprobe(ffprobe)
    if not executable:
        return None
    command = [
        executable,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,nb_frames,r_frame_rate,avg_frame_rate,sample_aspect_ratio",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        data = json.loads(result.stdout)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        return {"error": str(exc)}
    streams = data.get("streams") or []
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    duration = data.get("format", {}).get("duration")
    info: dict[str, Any] = {
        "duration": float(duration) if duration is not None else None,
        "has_video": video is not None,
        "has_audio": audio is not None,
    }
    if video:
        for key in ("width", "height", "codec_name", "sample_aspect_ratio", "nb_frames"):
            info[key] = video.get(key)
        rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
        if isinstance(rate, str) and "/" in rate:
            numerator, denominator = rate.split("/", 1)
            try:
                info["fps"] = float(numerator) / float(denominator)
            except (ValueError, ZeroDivisionError):
                info["fps"] = None
    return info


def _describe(path: str | Path, ffprobe: str | None, *, with_probe: bool) -> dict[str, Any]:
    target = Path(path)
    item: dict[str, Any] = {"path": str(target)}
    if target.is_file():
        item["sha256"] = sha256(target)
        item["size_bytes"] = target.stat().st_size
        if with_probe:
            probe = probe_media(target, ffprobe)
            if probe is not None:
                item["probe"] = probe
    else:
        item["exists"] = False
    return item


def build_shot_entry(
    plan: dict[str, Any],
    outputs: dict[str, str | Path],
    *,
    ffprobe: str | None = None,
    with_probe: bool = True,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "shot_id": plan["shot_id"],
        "rig_id": plan["camera"]["rig_id"],
        "frames": int(plan["frames"]),
        "fps": float(plan["fps"]),
        "resolution": list(plan["resolution"]),
        "duration_s": plan.get("duration_s"),
        "spec": plan["spec"],
        "camera": plan["camera"],
        "samples": plan["samples"],
        "outputs": {},
    }
    for kind, path in outputs.items():
        entry["outputs"][kind] = _describe(path, ffprobe, with_probe=with_probe and kind in {"master", "proxy"})
    return entry


def build_manifest(
    *,
    scene_id: str,
    fps: float,
    resolution: tuple[int, int] | list[int],
    shots: list[dict[str, Any]],
    proxy_spec: dict[str, int] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "scene_id": scene_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "fps": float(fps),
        "resolution": [int(resolution[0]), int(resolution[1])],
        "proxy": dict(proxy_spec or DEFAULT_PROXY),
        "shots": shots,
    }


def write_manifest(path: str | Path, manifest: dict[str, Any]) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def _check_video(item: dict[str, Any], *, fps: float | None, width: int | None, height: int | None,
                 frames: int | None, label: str, errors: list[str]) -> None:
    if not item.get("path"):
        errors.append(f"{label}: missing path")
        return
    if item.get("exists") is False or not Path(item["path"]).is_file():
        errors.append(f"{label}: file missing: {item['path']}")
        return
    probe = item.get("probe")
    if probe is None:
        return
    if probe.get("error"):
        errors.append(f"{label}: ffprobe failed: {probe['error']}")
        return
    if not probe.get("has_video"):
        errors.append(f"{label}: no video stream")
        return
    if width is not None and probe.get("width") != width:
        errors.append(f"{label}: width {probe.get('width')} != {width}")
    if height is not None and probe.get("height") != height:
        errors.append(f"{label}: height {probe.get('height')} != {height}")
    if fps is not None and probe.get("fps") is not None and abs(float(probe["fps"]) - fps) > 0.25:
        errors.append(f"{label}: fps {probe['fps']} != {fps}")
    if frames is not None and probe.get("nb_frames") is not None:
        actual = int(probe["nb_frames"])
        if abs(actual - frames) > max(2, round(frames * 0.02)):
            errors.append(f"{label}: frames {actual} != {frames}")


def verify_manifest(
    path: str | Path,
    *,
    ffprobe: str | None = None,
    check_sha: bool = True,
    check_probe: bool = True,
) -> dict[str, Any]:
    target = Path(path)
    errors: list[str] = []
    try:
        manifest = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"cannot read manifest: {exc}"], "shots": []}
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version {manifest.get('schema_version')} != {SCHEMA_VERSION}")
    fps = manifest.get("fps")
    resolution = manifest.get("resolution") or [None, None]
    proxy = manifest.get("proxy") or DEFAULT_PROXY
    shots = manifest.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("manifest has no shots")
        shots = []
    reports: list[dict[str, Any]] = []
    for shot in shots:
        shot_id = shot.get("shot_id", "<unknown>")
        shot_errors: list[str] = []
        outputs = shot.get("outputs") or {}
        for kind, item in outputs.items():
            if check_sha and item.get("sha256") and Path(item["path"]).is_file():
                actual = sha256(item["path"])
                if actual != item["sha256"]:
                    shot_errors.append(f"{shot_id}/{kind}: sha256 mismatch")
        shot_fps = float(shot.get("fps") or fps) if (shot.get("fps") or fps) is not None else None
        shot_res = shot.get("resolution") or resolution
        master = outputs.get("master", {})
        _check_video(
            master,
            fps=shot_fps,
            width=int(shot_res[0]) if shot_res[0] else None,
            height=int(shot_res[1]) if shot_res[1] else None,
            frames=int(shot.get("frames")) if shot.get("frames") else None,
            label=f"{shot_id}/master",
            errors=shot_errors,
        )
        proxy_item = outputs.get("proxy", {})
        _check_video(
            proxy_item,
            fps=float(proxy.get("fps", 12)),
            width=int(proxy.get("width", 864)),
            height=int(proxy.get("height", 480)),
            frames=round(float(shot.get("duration_s") or 0) * float(proxy.get("fps", 12))) or None,
            label=f"{shot_id}/proxy",
            errors=shot_errors,
        )
        for kind in ("contact_sheet", "still"):
            item = outputs.get(kind)
            if item and not Path(item["path"]).is_file():
                shot_errors.append(f"{shot_id}/{kind}: file missing: {item['path']}")
        errors.extend(shot_errors)
        reports.append({"shot_id": shot_id, "ok": not shot_errors, "errors": shot_errors})
    return {"ok": not errors, "errors": errors, "shots": reports}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", metavar="MANIFEST", help="verify a previz manifest")
    parser.add_argument("--print-manifest", metavar="MANIFEST", help="print a manifest")
    parser.add_argument("--ffprobe", help="explicit ffprobe path")
    parser.add_argument("--no-sha", action="store_true", help="skip SHA-256 checks")
    parser.add_argument("--no-probe", action="store_true", help="skip ffprobe media checks")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    if not (args.verify or args.print_manifest):
        parser.error("one of --verify or --print-manifest is required")
    if args.print_manifest:
        print(Path(args.print_manifest).read_text(encoding="utf-8"))
        return 0
    report = verify_manifest(
        args.verify,
        ffprobe=args.ffprobe,
        check_sha=not args.no_sha,
        check_probe=not args.no_probe,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("OK" if report["ok"] else "FAILED")
        for error in report["errors"]:
            print(f"- {error}")
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
