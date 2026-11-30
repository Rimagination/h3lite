#!/usr/bin/env python3
"""Resolve previz manifest references shared by h3_generate, showrunner and validator.

The previz manifest is produced by ``h3-whitemodel/scripts/whitemodel_multicam.py``.
A show can point at one manifest and select a shot per card; this module owns the
path/SHA/shot lookup checks so the three callers cannot drift.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from h3_paths import normalize_windows_path


class PrevizError(ValueError):
    """Raised when a previz manifest cannot satisfy a shot reference."""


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


def load_manifest(path: str | Path) -> tuple[Path, dict[str, Any]]:
    target = normalize_windows_path(str(path)).resolve()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PrevizError(f"cannot read previz manifest {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise PrevizError(f"previz manifest root must be an object: {target}")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise PrevizError(f"previz manifest has no shots: {target}")
    return target, data


def find_shot(manifest: dict[str, Any], shot_id: str | None = None) -> dict[str, Any]:
    shots = manifest.get("shots")
    if not isinstance(shots, list) or not shots:
        raise PrevizError("previz manifest has no shots")
    if shot_id:
        shot = next((item for item in shots if str(item.get("shot_id")) == str(shot_id)), None)
        if shot is None:
            available = ", ".join(str(item.get("shot_id")) for item in shots)
            raise PrevizError(f"shot_id {shot_id!r} not found in previz manifest; available: {available}")
        return shot
    if len(shots) == 1:
        return shots[0]
    available = ", ".join(str(item.get("shot_id")) for item in shots)
    raise PrevizError(f"previz manifest has multiple shots; pass a shot_id ({available})")


def resolve_shot(
    manifest: dict[str, Any],
    shot_id: str | None = None,
    *,
    manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Resolve a shot's reference (preferred), proxy, or master video.

    ``outputs.reference`` is the blurmove reference written by
    work/cozyclay_study/blurmove.py: camera and blocking guidance with the
    white-model detail removed. It wins over the raw proxy when present, and
    carries its own sha256 so provenance stays checkable.
    """
    shot = find_shot(manifest, shot_id)
    outputs = shot.get("outputs") if isinstance(shot.get("outputs"), dict) else {}
    kind = (
        "reference"
        if isinstance(outputs.get("reference"), dict)
        else "proxy"
        if isinstance(outputs.get("proxy"), dict)
        else "master"
    )
    item = outputs.get(kind)
    if not isinstance(item, dict) or not item.get("path"):
        raise PrevizError(f"shot {shot.get('shot_id')!r} has no reference, proxy or master output")
    path = normalize_windows_path(str(item["path"])).resolve()
    if not path.is_file():
        raise PrevizError(f"previz reference video does not exist: {path}")
    expected = item.get("sha256")
    if expected:
        actual = sha256_file(path)
        if actual != expected:
            where = f" (manifest: {manifest_path})" if manifest_path else ""
            raise PrevizError(f"previz reference sha256 mismatch for {path}{where}")
    return {
        "path": str(path),
        "shot_id": shot.get("shot_id"),
        "sha256": expected,
        "source_kind": kind,
        "spec": shot.get("spec"),
        "camera": shot.get("camera"),
    }


def resolve_reference(manifest_path: str | Path, shot_id: str | None = None) -> dict[str, Any]:
    target, manifest = load_manifest(manifest_path)
    return resolve_shot(manifest, shot_id, manifest_path=target)
