#!/usr/bin/env python3
"""Convert between a director markdown shot table and a ShotSpec shot list.

The director table stays human-readable; ShotSpec is the machine contract used
by ``h3-whitemodel``. This tool keeps both directions in one place.

Usage:
  python shot_table.py --from-table storyboard.md --target-object Hero --out shots.json
  python shot_table.py --to-table shots.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

WHITEMODEL_SCRIPTS = Path(__file__).resolve().parents[2] / "h3-whitemodel" / "scripts"
if str(WHITEMODEL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(WHITEMODEL_SCRIPTS))

import shot_spec  # noqa: E402

SHOT_SIZE_TOKENS = [
    ("extreme_close", ("大特写", "极特写", "extreme close", "ecu")),
    ("medium_close", ("中近景", "中近", "medium close", "mcu")),
    ("extreme_wide", ("大远景", "极远景", "extreme wide", "ews")),
    ("full", ("全景", "全身", "full shot", "full")),
    ("wide", ("远景", "wide shot", "wide", "ws")),
    ("close", ("近景", "特写", "close-up", "close up", "cu", "detail", "细节")),
    ("medium", ("中景", "medium shot", "medium", "med")),
]

ANGLE_TOKENS = [
    ("over_shoulder_l", ("过肩左", "左过肩", "ots left", "over shoulder left")),
    ("over_shoulder_r", ("过肩右", "右过肩", "ots right", "over shoulder right", "过肩", "ots")),
    ("overhead", ("鸟瞰", "俯视", "顶拍", "overhead", "top shot", "bird")),
    ("dutch", ("荷兰", "dutch")),
    ("high", ("俯拍", "高机位", "high angle", "high")),
    ("low", ("仰拍", "低机位", "low angle", "low")),
    ("side", ("侧拍", "侧面", "side view", "side")),
    ("back", ("背拍", "背面", "back view", "back")),
    ("front", ("正面", "front view", "front")),
    ("three_quarter", ("3/4", "四分之三", "three quarter", "three-quarter")),
]

MOVEMENT_TOKENS = [
    ("full_orbit", ("360", "环绕两周", "full orbit")),
    ("push_in", ("缓推", "推近", "推镜", "dolly in", "push in", "push")),
    ("pull_out", ("拉远", "后拉", "dolly out", "pull out", "pull")),
    ("orbit", ("环绕", "绕拍", "orbit", "arc")),
    ("follow", ("跟拍", "跟随", "follow")),
    ("crane", ("升降", "摇臂", "crane", "jib")),
    ("truck", ("横移", "平移", "truck", "track")),
    ("pan", ("摇镜", "摇", "pan")),
    ("tilt", ("俯仰", "tilt")),
    ("handheld", ("手持", "handheld")),
    ("static", ("固定", "锁机", "静止", "static", "locked")),
]

SHOT_SIZE_LABELS = {
    "extreme_wide": "EWS",
    "wide": "WIDE",
    "full": "FULL",
    "medium": "MEDIUM",
    "medium_close": "MCU",
    "close": "CU",
    "extreme_close": "ECU",
}

ANGLE_LABELS = {
    "front": "正面",
    "three_quarter": "3/4",
    "side": "侧面",
    "back": "背面",
    "over_shoulder_l": "过肩左",
    "over_shoulder_r": "过肩右",
    "high": "俯拍",
    "low": "仰拍",
    "overhead": "鸟瞰",
    "dutch": "荷兰角",
}

MOVEMENT_LABELS = {
    "static": "固定",
    "push_in": "缓推",
    "pull_out": "拉远",
    "pan": "摇",
    "tilt": "俯仰",
    "truck": "横移",
    "crane": "升降",
    "orbit": "环绕",
    "full_orbit": "360°环绕",
    "handheld": "手持",
    "follow": "跟拍",
}

COLUMN_HINTS = {
    "id": ("#", "镜号", "id", "序号"),
    "seconds": ("秒", "时长", "duration"),
    "shot_size": ("景别", "shot size", "size"),
    "camera": ("摄影机", "机位", "运镜", "camera"),
    "action": ("动作", "action"),
    "dialogue": ("台词", "声音", "对白", "dialogue", "audio"),
    "first": ("首帧", "first"),
    "last": ("尾帧", "last"),
    "route": ("路线", "route"),
}


def _clean(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    return text.strip()


def _cells(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [_clean(cell) for cell in text.split("|")]


def _parse_table(text: str) -> tuple[list[str], list[list[str]]]:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if "|" not in line:
            continue
        header = _cells(line)
        if not header or not any(header):
            continue
        if index + 1 >= len(lines):
            continue
        separator = lines[index + 1]
        if "|" not in separator or not re.search(r"-{3,}", separator):
            continue
        rows: list[list[str]] = []
        for row_line in lines[index + 2:]:
            if "|" not in row_line:
                break
            row = _cells(row_line)
            if any(row):
                rows.append(row)
        return header, rows
    raise ValueError("no markdown shot table found")


def _column_map(headers: list[str]) -> dict[str, int]:
    lower = [header.lower() for header in headers]
    result: dict[str, int] = {}
    for key, hints in COLUMN_HINTS.items():
        for index, header in enumerate(lower):
            if any(hint.lower() in header for hint in hints):
                result[key] = index
                break
    return result


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text.lower())


def _map_shot_size(text: str) -> str | None:
    compact = _compact(text)
    for size, tokens in SHOT_SIZE_TOKENS:
        if any(_compact(token) in compact for token in tokens):
            return size
    return None


def _map_angle(text: str) -> str | None:
    compact = _compact(text)
    for angle, tokens in ANGLE_TOKENS:
        if any(_compact(token) in compact for token in tokens):
            return angle
    return None


def _map_movement(text: str) -> str | None:
    compact = _compact(text)
    for movement, tokens in MOVEMENT_TOKENS:
        if any(_compact(token) in compact for token in tokens):
            return movement
    return None


def _parse_seconds(text: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else None


def _extract_lens(text: str) -> float | None:
    match = re.search(r"(\d{2,3})\s*mm", text, flags=re.IGNORECASE)
    return float(match.group(1)) if match else None


def _shot_id(text: str, index: int) -> str:
    text = text.strip()
    if text.isdigit():
        return f"s{int(text):02d}"
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_-")
    return cleaned or f"s{index:02d}"


def _parse_point(value: str) -> list[float]:
    parts = [part for part in re.split(r"[, ]+", value.strip()) if part]
    if len(parts) != 3:
        raise ValueError("--target-point must be x,y,z")
    return [float(part) for part in parts]


def convert_table(
    text: str,
    *,
    target_object: str | None = None,
    target_point: list[float] | None = None,
    foreground_object: str | None = None,
    fps: float = 24.0,
    resolution: str = "1344x768",
    lens: float = 35.0,
    angle: str | None = None,
    scene_id: str = "shot_table",
    default_duration: float = 5.0,
) -> tuple[dict[str, Any], list[str]]:
    if target_object is None and target_point is None:
        raise ValueError("--target-object or --target-point is required")
    headers, rows = _parse_table(text)
    columns = _column_map(headers)
    if "shot_size" not in columns or "camera" not in columns:
        raise ValueError("table needs 景别 and 摄影机 columns")

    warnings: list[str] = []
    shots: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        def cell(key: str) -> str:
            column = columns.get(key)
            return row[column] if column is not None and column < len(row) else ""

        size_text = cell("shot_size")
        size = _map_shot_size(size_text)
        if size is None:
            warnings.append(f"row {index}: unknown 景别 {size_text!r}; using medium")
            size = "medium"
        camera_text = cell("camera")
        movement = _map_movement(camera_text)
        if movement is None:
            warnings.append(f"row {index}: no movement in {camera_text!r}; using static")
            movement = "static"
        inferred_angle = _map_angle(camera_text)
        shot_angle = angle or inferred_angle or "three_quarter"
        seconds = _parse_seconds(cell("seconds")) or default_duration
        shot_lens = _extract_lens(camera_text) or lens
        if shot_angle in ("over_shoulder_l", "over_shoulder_r") and not foreground_object:
            warnings.append(
                f"row {index}: over-shoulder angle without --foreground-object; camera is angle-only"
            )
        notes = " | ".join(
            part for part in (
                cell("action"),
                f"声音: {cell('dialogue')}" if cell("dialogue") else "",
                f"路线: {cell('route')}" if cell("route") else "",
            ) if part
        )
        shot_data = {
            "shot_id": _shot_id(cell("id"), index),
            "shot_size": size,
            "angle": shot_angle,
            "movement": movement,
            "duration_s": round(seconds, 3),
            "lens_mm": shot_lens,
            "notes": notes or None,
        }
        if foreground_object and shot_angle in ("over_shoulder_l", "over_shoulder_r"):
            shot_data["foreground_object"] = foreground_object
        shots.append(shot_data)

    defaults: dict[str, Any] = {"lens_mm": lens, "fps": fps, "resolution": resolution}
    if target_object is not None:
        defaults["target_object"] = target_object
    if target_point is not None:
        defaults["target_point"] = target_point
    spec = {
        "schema_version": shot_spec.SCHEMA_VERSION,
        "scene_id": scene_id,
        "fps": fps,
        "resolution": resolution,
        "defaults": defaults,
        "shots": shots,
    }
    return spec, warnings


def spec_to_table(spec_path: str | Path) -> str:
    data = shot_spec.load_shot_list(spec_path)
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    for key in ("scene_id", "fps", "resolution", "scene_scale", "target_object", "target_point"):
        if key in data and key not in defaults:
            defaults[key] = data[key]
    lines = [
        "| # | 秒 | 景别 | 摄影机 | 动作（含完成态） | 台词/声音 | 首帧 | 尾帧 | 路线 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for index, shot in enumerate(data["shots"], start=1):
        plan = shot_spec.resolve_shot(shot, defaults)
        spec = plan["spec"]
        lens = float(spec["lens_mm"])
        camera = " / ".join(
            (
                ANGLE_LABELS.get(spec["angle"], spec["angle"]),
                MOVEMENT_LABELS.get(spec["movement"], spec["movement"]),
                f"{lens:g}mm",
            )
        )
        seconds = plan.get("duration_s")
        notes = str(shot.get("notes") or "—").replace("|", "/")
        lines.append(
            f"| {index} | {seconds if seconds is not None else '—'} | "
            f"{SHOT_SIZE_LABELS.get(spec['shot_size'], spec['shot_size'])} | {camera} | "
            f"{notes} | — | — | — | Ref2VA |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--from-table", help="markdown shot table")
    group.add_argument("--to-table", help="ShotSpec shot list JSON")
    parser.add_argument("--out", help="write output here instead of stdout")
    parser.add_argument("--target-object", help="scene object/prefix used for framing")
    parser.add_argument("--target-point", help="explicit target x,y,z")
    parser.add_argument("--foreground-object", help="near character for over-shoulder rows")
    parser.add_argument("--fps", type=float, default=24.0)
    parser.add_argument("--resolution", default="1344x768")
    parser.add_argument("--lens", type=float, default=35.0)
    parser.add_argument("--angle", choices=sorted(shot_spec.ANGLES), help="override inferred angle")
    parser.add_argument("--scene-id", default="shot_table")
    parser.add_argument("--default-duration", type=float, default=5.0)
    parser.add_argument("--strict", action="store_true", help="fail on conversion warnings")
    parser.add_argument("--json", action="store_true", help="print the converted shot list as JSON")
    args = parser.parse_args(argv)

    if args.to_table:
        table = spec_to_table(args.to_table)
        if args.out:
            Path(args.out).write_text(table, encoding="utf-8")
        else:
            print(table, end="")
        return 0

    text = Path(args.from_table).read_text(encoding="utf-8")
    try:
        spec, warnings = convert_table(
            text,
            target_object=args.target_object,
            target_point=_parse_point(args.target_point) if args.target_point else None,
            foreground_object=args.foreground_object,
            fps=args.fps,
            resolution=args.resolution,
            lens=args.lens,
            angle=args.angle,
            scene_id=args.scene_id,
            default_duration=args.default_duration,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    output = json.dumps(spec, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
    else:
        print(output)
    return 2 if args.strict and warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
