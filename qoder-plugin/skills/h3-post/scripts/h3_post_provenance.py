#!/usr/bin/env python3
"""Build a delivery provenance report for a finished H3 show.

Reads show.json, show_manifest.json, an optional previz_manifest.json and an
optional final video. It does not edit clips; it answers "which previz version
and which H3 run produced each shot, and is the delivery still consistent?"

Usage:
  python h3_post_provenance.py --spec projects/ep04/show.json --video final.mp4
  python h3_post_provenance.py --spec show.json --out provenance.json --json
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


def _load(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"cannot read {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"{target} must contain a JSON object")
    return data


def _resolve(base: Path, value: Any) -> Path | None:
    if value in (None, ""):
        return None
    expanded = Path(os.path.expandvars(str(value))).expanduser()
    return expanded if expanded.is_absolute() else (base / expanded)


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
    except OSError:
        return None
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


def probe_media(path: Path, ffprobe: str | None = None) -> dict[str, Any] | None:
    executable = find_ffprobe(ffprobe)
    if not executable or not path.is_file():
        return None
    command = [
        executable, "-v", "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,nb_frames,r_frame_rate,avg_frame_rate",
        "-of", "json", str(path),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=30)
        if completed.returncode != 0:
            return {"error": completed.stderr.strip()[-1000:]}
        data = json.loads(completed.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {"error": str(exc)}
    streams = data.get("streams") or []
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    duration = data.get("format", {}).get("duration")
    info: dict[str, Any] = {
        "duration_seconds": float(duration) if duration is not None else None,
        "has_video": video is not None,
        "has_audio": audio is not None,
    }
    if video:
        info["width"] = video.get("width")
        info["height"] = video.get("height")
        rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
        if isinstance(rate, str) and "/" in rate:
            numerator, denominator = rate.split("/", 1)
            try:
                info["fps"] = float(numerator) / float(denominator)
            except (ValueError, ZeroDivisionError):
                info["fps"] = None
    return info


def _resolve_previz_shot(
    manifest: dict[str, Any],
    shot_id: str | None,
    *,
    single_show_shot: bool,
    base: Path,
) -> dict[str, Any] | None:
    shots = manifest.get("shots")
    if not isinstance(shots, list) or not shots:
        return None
    selected = None
    if shot_id not in (None, ""):
        selected = next((item for item in shots if str(item.get("shot_id")) == str(shot_id)), None)
    elif single_show_shot and len(shots) == 1:
        selected = shots[0]
    if selected is None:
        return None
    outputs = selected.get("outputs") if isinstance(selected.get("outputs"), dict) else {}
    kind = "proxy" if isinstance(outputs.get("proxy"), dict) else "master"
    item = outputs.get(kind)
    if not isinstance(item, dict) or not item.get("path"):
        return {"shot_id": selected.get("shot_id"), "error": "no proxy/master output"}
    path = _resolve(base, item["path"])
    camera = selected.get("camera") if isinstance(selected.get("camera"), dict) else {}
    return {
        "shot_id": selected.get("shot_id"),
        "source_kind": kind,
        "path": str(path) if path else None,
        "exists": bool(path and path.is_file()),
        "sha256": item.get("sha256"),
        "rig_id": camera.get("rig_id"),
        "shot_size": camera.get("shot_size"),
        "angle": camera.get("angle"),
        "movement": camera.get("movement"),
        "lens_mm": camera.get("lens_mm"),
        "follow_target": camera.get("follow_target"),
        "ots": camera.get("ots"),
    }


def build_report(
    spec_path: str | Path,
    *,
    show_manifest_path: str | Path | None = None,
    previz_manifest_path: str | Path | None = None,
    video_path: str | Path | None = None,
    check_sha: bool = True,
    ffprobe: str | None = None,
) -> dict[str, Any]:
    spec_file = Path(spec_path).expanduser().resolve()
    base = spec_file.parent
    spec = _load(spec_file)
    defaults = spec.get("defaults") if isinstance(spec.get("defaults"), dict) else {}

    manifest_file = (
        Path(show_manifest_path).expanduser().resolve()
        if show_manifest_path
        else base / "show_manifest.json"
    )
    show_manifest = _load(manifest_file) if manifest_file.is_file() else {}
    run_shots = show_manifest.get("shots") if isinstance(show_manifest.get("shots"), dict) else {}

    previz_value = previz_manifest_path or spec.get("previz_manifest")
    previz_file = _resolve(base, previz_value) if previz_value else None
    previz_manifest = _load(previz_file) if previz_file and previz_file.is_file() else None

    shots = spec.get("shots") if isinstance(spec.get("shots"), list) else []
    single_show_shot = len(shots) == 1
    reports: dict[str, Any] = {}
    counts = {"ok": 0, "warn": 0, "fail": 0}
    expected_duration = 0.0

    for index, shot in enumerate(shots, start=1):
        if not isinstance(shot, dict):
            continue
        shot_id = str(shot.get("id") or f"shot{index}")
        checks: list[str] = []
        warnings: list[str] = []
        run = run_shots.get(shot_id) if isinstance(run_shots.get(shot_id), dict) else {}
        outputs = run.get("outputs") if isinstance(run.get("outputs"), list) else []
        selected_output = next((item for item in outputs if isinstance(item, dict) and item.get("verified")), None)
        if selected_output is None:
            selected_output = next((item for item in outputs if isinstance(item, dict) and item.get("path")), None)
        output_path = Path(str(selected_output["path"])) if selected_output and selected_output.get("path") else None
        output_info: dict[str, Any] = {}
        if output_path is not None:
            output_info = {
                "path": str(output_path),
                "exists": output_path.is_file(),
                "verified": selected_output.get("verified"),
                "duration_seconds": selected_output.get("duration_seconds"),
                "frame_count": selected_output.get("frame_count"),
                "fps": selected_output.get("fps"),
            }
            if check_sha and output_path.is_file():
                output_info["sha256"] = sha256_file(output_path)
            if output_info.get("duration_seconds"):
                expected_duration += float(output_info["duration_seconds"])
        else:
            warnings.append("no H3 output recorded")

        if run.get("state") == "completed" and run.get("ok") is True:
            checks.append("run completed")
        elif not run:
            checks.append("show_manifest entry missing")
        else:
            warnings.append(f"run state {run.get('state')!r}, ok={run.get('ok')}")
        if output_path is not None and not output_path.is_file():
            warnings.append("output file missing")

        white = shot.get("white_model") if isinstance(shot.get("white_model"), dict) else None
        white_info: dict[str, Any] = {}
        if white:
            white_info = {
                "source": white.get("source"),
                "proxy": white.get("proxy"),
                "version": white.get("version"),
            }
            if not white.get("version"):
                warnings.append("white_model.version missing")
            else:
                checks.append("white-model version recorded")

        previz_info = None
        previz_shot = shot.get("previz_shot")
        if previz_manifest is not None and (previz_shot not in (None, "") or single_show_shot):
            previz_info = _resolve_previz_shot(
                previz_manifest,
                previz_shot,
                single_show_shot=single_show_shot,
                base=previz_file.parent if previz_file else base,
            )
            if previz_info is None:
                warnings.append("previz_shot not resolved in previz manifest")
            else:
                checks.append(f"previz {previz_info.get('source_kind')} recorded")
                if not previz_info.get("exists"):
                    warnings.append("previz proxy file missing")
                if check_sha and previz_info.get("path") and previz_info.get("sha256"):
                    actual = sha256_file(Path(previz_info["path"]))
                    previz_info["sha256_actual"] = actual
                    if actual != previz_info["sha256"]:
                        warnings.append("previz proxy sha256 mismatch")
                    else:
                        checks.append("previz proxy sha256 verified")
                proxy_value = white_info.get("proxy")
                if proxy_value and previz_info.get("path"):
                    proxy_path = _resolve(base, proxy_value)
                    if proxy_path and proxy_path.resolve() != Path(previz_info["path"]).resolve():
                        warnings.append("white_model.proxy differs from previz manifest")
        elif previz_shot not in (None, ""):
            warnings.append("previz_shot set but no previz manifest found")

        if any("missing" in warning or "differs" in warning or "not resolved" in warning for warning in warnings):
            status = "warn" if run else "fail"
        elif warnings:
            status = "warn"
        else:
            status = "ok"
        if not run or (output_path is not None and not output_path.is_file()):
            status = "fail"
        if any("sha256 mismatch" in warning or "differs from previz" in warning for warning in warnings):
            status = "fail"
        counts[status] += 1
        reports[shot_id] = {
            "prompt": shot.get("prompt"),
            "mode": shot.get("mode", defaults.get("mode")),
            "template": shot.get("template", defaults.get("template")),
            "state": run.get("state"),
            "ok": run.get("ok"),
            "prompt_id": run.get("prompt_id"),
            "run_manifest": run.get("run_manifest"),
            "output": output_info or None,
            "white_model": white_info or None,
            "previz": previz_info,
            "checks": checks,
            "warnings": warnings,
            "status": status,
        }

    final_video = None
    if video_path:
        target = Path(video_path).expanduser().resolve()
        final_video = {
            "path": str(target),
            "exists": target.is_file(),
            "probe": probe_media(target, ffprobe),
        }
        if target.is_file() and final_video["probe"] and final_video["probe"].get("duration_seconds"):
            actual = float(final_video["probe"]["duration_seconds"])
            if expected_duration and abs(actual - expected_duration) > max(0.5, expected_duration * 0.02):
                final_video["duration_warning"] = (
                    f"final {actual:.3f}s vs summed shots {expected_duration:.3f}s"
                )
                counts["warn"] += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "project": spec.get("project"),
        "spec": str(spec_file),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "deliverable": spec.get("deliverable"),
        "version_lock": spec.get("version_lock"),
        "show_manifest": str(manifest_file) if manifest_file.is_file() else None,
        "previz_manifest": {
            "path": str(previz_file) if previz_file else None,
            "exists": bool(previz_file and previz_file.is_file()),
            "sha256": sha256_file(previz_file) if check_sha and previz_file and previz_file.is_file() else None,
            "scene_id": previz_manifest.get("scene_id") if previz_manifest else None,
        }
        if previz_file
        else None,
        "shots": reports,
        "video": final_video,
        "expected_duration_seconds": round(expected_duration, 4),
        "summary": {
            "shots": len(reports),
            "ok": counts["ok"],
            "warn": counts["warn"],
            "fail": counts["fail"],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, help="show.json")
    parser.add_argument("--show-manifest", help="show_manifest.json (default: beside show.json)")
    parser.add_argument("--previz-manifest", help="previz_manifest.json (default: show.json previz_manifest)")
    parser.add_argument("--video", help="final delivered mp4")
    parser.add_argument("--out", help="write the JSON report here")
    parser.add_argument("--ffprobe", help="explicit ffprobe path")
    parser.add_argument("--no-sha", action="store_true", help="skip SHA-256 calculations")
    parser.add_argument("--strict", action="store_true", help="exit 2 on warnings as well as failures")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    report = build_report(
        args.spec,
        show_manifest_path=args.show_manifest,
        previz_manifest_path=args.previz_manifest,
        video_path=args.video,
        check_sha=not args.no_sha,
        ffprobe=args.ffprobe,
    )
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        summary = report["summary"]
        print(f"project: {report.get('project')}")
        print(f"shots: {summary['ok']} ok, {summary['warn']} warn, {summary['fail']} fail")
        for shot_id, item in report["shots"].items():
            print(f"{shot_id}: {item['status']}")
            for warning in item["warnings"]:
                print(f"  - {warning}")
        if report.get("video"):
            video = report["video"]
            print(f"video: {video['path']} exists={video['exists']}")
            if video.get("duration_warning"):
                print(f"  - {video['duration_warning']}")
    failed = report["summary"]["fail"] > 0
    warned = report["summary"]["warn"] > 0
    return 2 if failed or (args.strict and warned) else 0


if __name__ == "__main__":
    raise SystemExit(main())
