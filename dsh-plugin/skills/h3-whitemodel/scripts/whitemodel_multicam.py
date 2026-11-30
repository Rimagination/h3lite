#!/usr/bin/env python3
"""Render one scene through multiple ShotSpec cameras and build a previz manifest.

Usage:
  blender -b scene.blend --python whitemodel_multicam.py -- \
    --shots shots.json --outdir D:/work/multicam --res 1344x768 --fps 24

The loaded .blend supplies the set, characters and props; this script only owns
cameras, frame ranges, Workbench render settings, encoding and the manifest.
Each shot gets its own camera object and keyframes, so the saved .blend can be
reopened and inspected.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import camera_rigs  # noqa: E402
import previz_manifest  # noqa: E402
import shot_spec  # noqa: E402

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(key, default=None):
    return ARGV[ARGV.index(key) + 1] if key in ARGV else default


def flag(key):
    return key in ARGV


SHOTS_PATH = arg("--shots")
OUTDIR = Path(arg("--outdir", r"E:\Blender\multicam")).expanduser().resolve()
RES_OVERRIDE = arg("--res")
FPS_OVERRIDE = arg("--fps")
FRAMES_OVERRIDE = arg("--frames")
SCENE_ID = arg("--scene-id")
ENGINE = arg("--engine", "workbench")
SHADING = arg("--shading", "MATERIAL")
SINGLE_COLOR = tuple(float(v) for v in arg("--single-color", "0.68,0.68,0.68").split(","))
ONLY = [value for value in (arg("--only", "") or "").split(",") if value]
DRY_RUN = flag("--dry-run")
FRAMES_ONLY = flag("--frames-only")
PREVIEW = flag("--preview")
PREVIEW_FRAME = int(arg("--preview-frame", "-1"))
NO_ENCODE = FRAMES_ONLY or PREVIEW or flag("--no-encode")
NO_PROXY = FRAMES_ONLY or PREVIEW or flag("--no-proxy")
NO_CONTACT = FRAMES_ONLY or PREVIEW or flag("--no-contact")
SAVE_BLEND = arg("--save-blend")
CONTACT_FRAMES = int(arg("--contact-frames", "5"))
NO_GRID = flag("--no-grid")

if not SHOTS_PATH:
    raise SystemExit("--shots is required")


def find_tool(name: str, explicit: str | None) -> str | None:
    if explicit:
        return explicit
    env_value = os.environ.get(f"H3LITE_{name.upper()}")
    if env_value and Path(env_value).is_file():
        return env_value
    found = shutil.which(name)
    if found:
        return found
    for candidate in (
        Path("E:/MiniMax-H3/ComfyUI") / f"{name}.exe",
        Path.home() / "ComfyUI" / f"{name}.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


FFMPEG = find_tool("ffmpeg", arg("--ffmpeg"))
FFPROBE = find_tool("ffprobe", arg("--ffprobe"))


def run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(command)}\n{result.stderr[-2000:]}")


def encode_master(frames_dir: Path, output: Path, fps: float) -> None:
    if not FFMPEG:
        raise RuntimeError("ffmpeg not found; pass --ffmpeg, set H3LITE_FFMPEG, or use --frames-only")
    run([
        FFMPEG, "-y", "-loglevel", "error",
        "-framerate", f"{fps:g}",
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
        "-movflags", "+faststart", str(output),
    ])


def make_proxy(master: Path, output: Path, proxy: dict[str, int]) -> None:
    if not FFMPEG:
        return
    run([
        FFMPEG, "-y", "-loglevel", "error", "-i", str(master), "-an", "-sn",
        "-vf", f"fps={proxy['fps']},scale={proxy['width']}:{proxy['height']}:flags=lanczos,setsar=1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ])


def make_contact(master: Path, output: Path, duration: float, count: int) -> None:
    if not FFMPEG:
        return
    rate = max(count / max(duration, 0.1), 0.01)
    run([
        FFMPEG, "-y", "-loglevel", "error", "-i", str(master), "-an",
        "-vf", f"fps={rate:.6f},scale=480:-1,tile={count}x1",
        "-frames:v", "1", str(output),
    ])


def make_grid(frames: list[Path], output: Path, columns: int = 3) -> None:
    """Compose one middle frame per shot into a 3-column overview grid."""
    if not FFMPEG or not frames:
        return
    rows = (len(frames) + columns - 1) // columns
    filler = output.parent / "_grid_filler.png"
    run([
        FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
        "-i", "color=c=black:s=640x360", "-frames:v", "1", str(filler),
    ])
    inputs = list(frames) + [filler] * (rows * columns - len(frames))
    command = [FFMPEG, "-y", "-loglevel", "error"]
    for path in inputs:
        command.extend(["-i", str(path)])
    filters = [
        f"[{index}:v]scale=640:360:force_original_aspect_ratio=decrease,"
        f"pad=640:360:(ow-iw)/2:(oh-ih)/2,setsar=1[v{index}]"
        for index in range(len(inputs))
    ]
    row_labels = []
    for row in range(rows):
        labels = "".join(f"[v{row * columns + column}]" for column in range(columns))
        filters.append(f"{labels}hstack=inputs={columns}[row{row}]")
        row_labels.append(f"[row{row}]")
    if rows == 1:
        output_label = "[row0]"
    else:
        filters.append(f"{''.join(row_labels)}vstack=inputs={rows}[out]")
        output_label = "[out]"
    command.extend(["-filter_complex", ";".join(filters), "-map", output_label, "-frames:v", "1", str(output)])
    run(command)
    filler.unlink(missing_ok=True)


def main() -> int:
    try:
        data = shot_spec.load_shot_list(SHOTS_PATH)
    except shot_spec.ShotSpecError as exc:
        raise SystemExit(f"invalid shot list: {exc}")
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    for key in ("scene_id", "fps", "resolution", "scene_scale", "target_object", "target_point"):
        if key in data and key not in defaults:
            defaults[key] = data[key]
    if FPS_OVERRIDE:
        defaults["fps"] = float(FPS_OVERRIDE)
    if RES_OVERRIDE:
        defaults["resolution"] = shot_spec.parse_resolution(RES_OVERRIDE)

    scene = bpy.context.scene
    scene_id = SCENE_ID or str(defaults.get("scene_id") or Path(bpy.data.filepath).stem or "scene")
    shots = data["shots"]
    if ONLY:
        shots = [shot for shot in shots if str(shot.get("shot_id")) in ONLY]
        if not shots:
            raise SystemExit(f"no shots matched --only {','.join(ONLY)}")

    OUTDIR.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    grid_frames: list[Path] = []
    grid_path: Path | None = None
    original_camera = scene.camera
    original_frame = scene.frame_current
    try:
        for shot in shots:
            plan = shot_spec.resolve_shot(shot, defaults)
            # Bind targets at the shot's first frame, not the previous shot's last frame.
            scene.frame_set(0)
            plan = camera_rigs.bind_plan(plan)
            if FRAMES_OVERRIDE:
                plan["frames"] = max(int(FRAMES_OVERRIDE), 1)
                plan["duration_s"] = round(plan["frames"] / plan["fps"], 4)
            shot_id = plan["shot_id"]
            print(f"MULTICAM_PLAN {shot_id} rig={plan['camera']['rig_id']} frames={plan['frames']} "
                  f"res={plan['resolution'][0]}x{plan['resolution'][1]} prompt={shot_spec.prompt_fragment(plan)}",
                  flush=True)
            if DRY_RUN:
                entry = previz_manifest.build_shot_entry(
                    plan, {}, ffprobe=FFPROBE, with_probe=False)
                entry["prompt_fragment"] = shot_spec.prompt_fragment(plan)
                entries.append(entry)
                continue

            camera = camera_rigs.ensure_camera(f"PrevizCam_{shot_id}")
            scene.camera = camera
            camera_rigs.configure_render(scene, tuple(plan["resolution"]), plan["fps"])
            if ENGINE == "workbench":
                camera_rigs.configure_workbench(scene, SHADING, SINGLE_COLOR)
            scene.frame_start = 0
            scene.frame_end = max(plan["frames"] - 1, 0)

            shot_dir = OUTDIR / shot_id
            frames_dir = shot_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            if PREVIEW:
                frame = PREVIEW_FRAME if PREVIEW_FRAME >= 0 else plan["frames"] // 2
                frame = min(max(frame, 0), max(plan["frames"] - 1, 0))
                scene.frame_set(frame)
                camera_rigs.apply_plan(camera, plan, frame, keyframe=False)
                preview_path = shot_dir / "preview.png"
                scene.render.filepath = str(preview_path.resolve())
                bpy.ops.render.render(write_still=True)
                grid_frames.append(preview_path)
                print(f"MULTICAM_PREVIEW {shot_id} frame={frame}", flush=True)
                continue
            for frame in range(plan["frames"]):
                scene.frame_set(frame)
                camera_rigs.apply_plan(camera, plan, frame, keyframe=True)
                scene.render.filepath = str((frames_dir / f"frame_{frame:04d}.png").resolve())
                bpy.ops.render.render(write_still=True)
                if frame % 12 == 0:
                    print(f"MULTICAM_FRAME {shot_id} {frame}/{plan['frames']}", flush=True)

            grid_frames.append(frames_dir / f"frame_{plan['frames'] // 2:04d}.png")
            outputs: dict[str, Path] = {}
            master = shot_dir / "master.mp4"
            if not NO_ENCODE:
                encode_master(frames_dir, master, plan["fps"])
                outputs["master"] = master
            if not NO_PROXY and master.is_file():
                proxy = shot_dir / "proxy.mp4"
                make_proxy(master, proxy, previz_manifest.DEFAULT_PROXY)
                outputs["proxy"] = proxy
            if not NO_CONTACT and master.is_file():
                contact = shot_dir / "contact.jpg"
                make_contact(master, contact, float(plan.get("duration_s") or 0), CONTACT_FRAMES)
                outputs["contact_sheet"] = contact

            entry = previz_manifest.build_shot_entry(
                plan, outputs, ffprobe=FFPROBE, with_probe=not NO_ENCODE)
            entry["prompt_fragment"] = shot_spec.prompt_fragment(plan)
            entry["frames_dir"] = str(frames_dir)
            entries.append(entry)
            print(f"MULTICAM_SHOT_OK {shot_id} master={master if master.is_file() else '-'}", flush=True)
    finally:
        scene.camera = original_camera
        scene.frame_set(original_frame)

    if PREVIEW:
        if grid_frames:
            try:
                preview_grid = OUTDIR / "multicam_preview.jpg"
                make_grid(grid_frames, preview_grid)
                print(f"MULTICAM_PREVIEW_GRID {preview_grid}", flush=True)
            except Exception as exc:
                print(f"MULTICAM_WARNING preview grid failed: {exc}", flush=True)
        print(f"MULTICAM_PREVIEW_OK {len(grid_frames)}", flush=True)
        return 0

    if not NO_GRID and not DRY_RUN and not FRAMES_ONLY and len(grid_frames) >= 2:
        try:
            grid_path = OUTDIR / "multicam_grid.jpg"
            make_grid(grid_frames, grid_path)
            print(f"MULTICAM_GRID {grid_path}", flush=True)
        except Exception as exc:
            grid_path = None
            print(f"MULTICAM_WARNING grid failed: {exc}", flush=True)

    if not DRY_RUN and not FRAMES_ONLY:
        manifest = previz_manifest.build_manifest(
            scene_id=scene_id,
            fps=float(defaults.get("fps") or 24),
            resolution=shot_spec.parse_resolution(defaults.get("resolution") or "1344x768"),
            shots=entries,
        )
        if grid_path is not None and grid_path.is_file():
            manifest["grid"] = str(grid_path)
        path = previz_manifest.write_manifest(OUTDIR / "previz_manifest.json", manifest)
        print(f"MULTICAM_MANIFEST {path}", flush=True)
        report = previz_manifest.verify_manifest(path, ffprobe=FFPROBE)
        print(f"MULTICAM_VERIFY {'OK' if report['ok'] else 'FAILED'}", flush=True)
        for error in report["errors"]:
            print(f"MULTICAM_ERROR {error}", flush=True)
        if not report["ok"]:
            return 2

    if SAVE_BLEND:
        bpy.ops.wm.save_as_mainfile(filepath=SAVE_BLEND)
        print(f"MULTICAM_BLEND {SAVE_BLEND}", flush=True)

    print("MULTICAM_OK", len(entries), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
