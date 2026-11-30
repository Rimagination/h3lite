#!/usr/bin/env python3
"""H3Lite Workbench: a local, single-page prompt-and-preview console.

No external Python dependencies. It reads existing show.json/prompt files,
submits a shot through h3_generate.py, polls h3_status.py, and serves the
finished video back to the browser.

Run:
  python server.py
  python server.py --port 8765 --open
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen

from camera_words import describe_manifest

ROOT = Path(__file__).resolve().parent
DEFAULT_PROJECTS_ROOT = ROOT.parent / "projects"
DEFAULT_SKILLS_ROOT = ROOT.parent / "qoder-plugin" / "skills"
if not DEFAULT_SKILLS_ROOT.is_dir():
    DEFAULT_SKILLS_ROOT = ROOT.parent / "work" / "gallery_repo" / "qoder-plugin" / "skills"
PROJECTS_ROOT = Path(os.environ.get("H3_WORKBENCH_PROJECTS", str(DEFAULT_PROJECTS_ROOT))).resolve()
SKILLS_ROOT = Path(os.environ.get("H3_WORKBENCH_SKILLS", str(DEFAULT_SKILLS_ROOT))).resolve()
H3_GENERATE = SKILLS_ROOT / "h3-generate" / "scripts" / "h3_generate.py"
H3_STATUS = SKILLS_ROOT / "h3-generate" / "scripts" / "h3_status.py"
COMFYUI = Path(os.environ.get("H3_WORKBENCH_COMFYUI", r"E:\MiniMax-H3\ComfyUI")).resolve()
AGENT_TOKEN = os.environ.get("H3_AGENT_TOKEN", "").strip()
OUTPUT_DIR = COMFYUI / "output"
COMFYUI_URL = os.environ.get("H3_WORKBENCH_COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
PREVIEW_DIR = ROOT / "previews"
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()
TAKES_LOCK = threading.Lock()
JOBS_FILE = Path(os.environ.get("H3_WORKBENCH_JOBS", str(ROOT / "jobs.json"))).expanduser()
QUEUE_GUARD = os.environ.get("H3_WORKBENCH_QUEUE_GUARD", "1").strip().lower() not in {"0", "false", "off", "no"}
ACTIVE_JOB_STATES = {"starting", "submitting", "queued", "queued_or_running", "running"}
TERMINAL_JOB_STATES = {"success", "failed", "cancelled", "interrupted"}
ASSISTANT_CONFIG_FILE = ROOT / "assistant_config.json"
ASSISTANT_LOCK = threading.Lock()
MAX_UPLOAD_BYTES = max(1, int(os.environ.get("H3_WORKBENCH_MAX_UPLOAD_MB", "512"))) * 1024 * 1024
ASSISTANT_DEFAULTS: dict[str, Any] = {
    "base_url": "",
    "api_key": "",
    "model": "",
    "temperature": 0.4,
    "max_tokens": 4096,
}
ASSISTANT_MAX_ROUNDS = 6
ASSISTANT_MAX_TOOL_CHARS = 12000
try:
    if JOBS_FILE.is_file():
        loaded_jobs = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        if isinstance(loaded_jobs, dict):
            JOBS.update(loaded_jobs)
except (OSError, json.JSONDecodeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class QueueBusy(RuntimeError):
    """The GPU/queue is not free; the request should not enqueue another job."""


def _parse_time(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _job_elapsed_seconds(job: dict[str, Any]) -> float:
    started = _parse_time(job.get("created_at"))
    if started is None:
        return float(job.get("elapsed_seconds") or 0)
    return max(0.0, (datetime.now(timezone.utc) - started).total_seconds())


def _job_profile(job: dict[str, Any]) -> str:
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    profile = str(meta.get("profile") or "").strip().lower()
    if profile:
        return profile
    command = [str(item) for item in (job.get("command") or [])]
    for index, item in enumerate(command[:-1]):
        if item == "--profile":
            return command[index + 1].strip().lower()
    steps = meta.get("steps")
    if steps in (None, ""):
        for index, item in enumerate(command[:-1]):
            if item == "--steps":
                steps = command[index + 1]
                break
    try:
        number = int(steps) if steps not in (None, "") else 0
    except (TypeError, ValueError):
        number = 0
    if 0 < number <= 4:
        return "fast"
    if number <= 6:
        return "balanced"
    if number:
        return "quality"
    return ""


def _job_timeout_seconds(job: dict[str, Any]) -> int:
    """A profile-aware deadline; quality runs can legitimately take 10-15 min."""
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    profile = _job_profile(job)
    base = {"fast": 6 * 60, "balanced": 12 * 60, "quality": 20 * 60}.get(profile, 12 * 60)
    try:
        length = int(meta.get("length") or 124)
    except (TypeError, ValueError):
        length = 124
    base *= max(1.0, length / 124.0)
    resolution = str(meta.get("resolution") or "").lower()
    if resolution in {"640x352", "352x640"}:
        base *= 0.6
    return int(min(30 * 60, max(4 * 60, base)))


def _active_jobs() -> list[dict[str, Any]]:
    with JOBS_LOCK:
        return [
            job for job in JOBS.values()
            if str(job.get("state") or "") in ACTIVE_JOB_STATES
        ]


def _comfy_request(path: str, *, body: dict[str, Any] | None = None, timeout: float = 4.0) -> Any:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(
        COMFYUI_URL + path,
        data=data,
        headers=headers,
        method="POST" if data is not None else "GET",
    )
    with urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8", errors="replace")
    return json.loads(raw) if raw.strip() else {}


def _comfy_queue_ids() -> tuple[set[str], set[str]] | None:
    try:
        data = _comfy_request("/queue", timeout=3.0)
    except (OSError, URLError, ValueError, json.JSONDecodeError):
        return None
    running: set[str] = set()
    pending: set[str] = set()
    for key, target in (("queue_running", running), ("queue_pending", pending)):
        for item in data.get(key) or []:
            if isinstance(item, (list, tuple)) and len(item) > 1 and item[1]:
                target.add(str(item[1]))
    return running, pending


def _comfy_cancel(prompt_id: str) -> tuple[bool, str]:
    """Best-effort removal of a running or pending ComfyUI prompt."""
    warnings: list[str] = []
    ok = True
    try:
        _comfy_request("/interrupt", body={"prompt_id": prompt_id}, timeout=4.0)
    except (OSError, URLError, ValueError, json.JSONDecodeError) as exc:
        ok = False
        warnings.append(f"interrupt: {exc}")
    try:
        _comfy_request("/queue", body={"delete": [prompt_id]}, timeout=4.0)
    except (OSError, URLError, ValueError, json.JSONDecodeError) as exc:
        ok = False
        warnings.append(f"queue delete: {exc}")
    return ok, "; ".join(warnings)


def _queue_busy_message() -> str | None:
    active = _active_jobs()
    if active:
        job = active[0]
        meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
        label = str(job.get("name") or "").strip() or f"{Path(str(meta.get('project') or '')).name} · {meta.get('shot_id') or ''}".strip(" ·")
        return (
            f"工作台还有 {len(active)} 条任务在运行/排队（{label or job.get('id')}）。"
            "等它结束后再提交，或在任务页取消它。"
        )
    queue = _comfy_queue_ids()
    if queue is None:
        return (
            f"无法连接 ComfyUI（{COMFYUI_URL}）。先启动 ComfyUI，再提交任务。"
        )
    running, pending = queue
    total = len(running) + len(pending)
    if total:
        return (
            f"ComfyUI 队列里还有 {total} 条任务（运行 {len(running)} / 排队 {len(pending)}）。"
            "等工作台或 ComfyUI 空闲后再提交；如果是残留任务，先在任务页取消，或重启 ComfyUI 清空队列。"
        )
    return None


def _ensure_queue_available() -> None:
    if not QUEUE_GUARD:
        return
    message = _queue_busy_message()
    if message:
        raise QueueBusy(message)


def _slug(value: str, fallback: str = "shot") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._-")
    return cleaned or fallback


def _project_dir(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECTS_ROOT / path
    path = path.resolve()
    if path != PROJECTS_ROOT and PROJECTS_ROOT not in path.parents:
        raise ValueError(f"project is outside projects root: {path}")
    if not path.is_dir():
        raise ValueError(f"project not found: {path}")
    return path


def _file_under(value: str, root: Path, suffixes: tuple[str, ...] | None = None) -> Path:
    root = root.expanduser().resolve()
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if path != root and root not in path.parents:
        raise ValueError(f"path is outside allowed root: {path}")
    if not path.is_file():
        raise ValueError(f"file not found: {path}")
    if suffixes and path.suffix.lower() not in suffixes:
        raise ValueError(f"unexpected file type: {path.suffix}")
    return path


ASSET_KINDS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "ref": ("refs", (".png", ".jpg", ".jpeg", ".webp"), "image"),
    "previz": ("previz", (".mp4", ".mov", ".webm", ".m4v"), "video"),
    "previz_manifest": ("previz", (".json",), "manifest"),
}


def _safe_filename(value: str, fallback: str = "asset") -> str:
    name = Path(str(value or "")).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" .")
    return name[:160] or fallback


def _asset_destination(project: Path, kind: str, filename: str) -> tuple[Path, str]:
    spec = ASSET_KINDS.get(kind)
    if spec is None:
        raise ValueError(f"unknown asset kind: {kind}")
    folder, suffixes, label = spec
    name = _safe_filename(filename, f"{label}.bin")
    if Path(name).suffix.lower() not in suffixes:
        raise ValueError(f"{label} type must be one of: {', '.join(suffixes)}")
    target_dir = project / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / name
    if destination.exists():
        destination = target_dir / f"{destination.stem}_{uuid.uuid4().hex[:6]}{destination.suffix}"
    return destination, f"{folder}/{destination.name}"


def _validate_asset_file(path: Path, kind: str) -> None:
    spec = ASSET_KINDS.get(kind)
    if spec is None:
        raise ValueError(f"unknown asset kind: {kind}")
    if not path.is_file():
        raise ValueError(f"asset not found: {path}")
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError(f"asset is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    if kind == "previz_manifest":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"previz manifest is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("previz manifest must be a JSON object")


def import_asset(project_value: str, source_value: str, kind: str) -> dict[str, Any]:
    project = _project_dir(project_value)
    source = Path(str(source_value or "")).expanduser().resolve()
    _validate_asset_file(source, kind)
    destination, relative = _asset_destination(project, kind, source.name)
    temporary = destination.with_name(destination.name + ".part")
    try:
        shutil.copy2(source, temporary)
        _validate_asset_file(temporary, kind)
        temporary.replace(destination)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    return {
        "ok": True,
        "kind": kind,
        "path": relative,
        "name": destination.name,
        "size": destination.stat().st_size,
    }



def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def _first_existing(root: Path, relatives: tuple[str, ...]) -> str | None:
    for relative in relatives:
        candidate = root / relative
        if candidate.is_file():
            return str(candidate)
    return None


def _video_thumb(video_path: str, key: str) -> str | None:
    ffmpeg = COMFYUI / "ffmpeg.exe"
    target = PREVIEW_DIR / f"thumb_{_slug(key)}.jpg"
    if target.is_file():
        return str(target)
    if not ffmpeg.is_file() or not Path(video_path).is_file():
        return None
    try:
        subprocess.run(
            [str(ffmpeg), "-y", "-loglevel", "error", "-ss", "1", "-i", video_path,
             "-frames:v", "1", "-vf", "scale=640:-2", str(target)],
            capture_output=True, timeout=60, check=False,
        )
    except OSError:
        return None
    return str(target) if target.is_file() else None


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def _project_refs(project: Path) -> list[str]:
    refs_dir = project / "refs"
    if not refs_dir.is_dir():
        return []
    return sorted(
        f"refs/{path.name}" for path in refs_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


def _manifest_output(project: Path) -> str | None:
    path = project / "show_manifest.json"
    if not path.is_file():
        return None
    try:
        data = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    shots = data.get("shots")
    if not isinstance(shots, dict):
        return None
    for shot in shots.values():
        if not isinstance(shot, dict):
            continue
        for item in shot.get("outputs") or []:
            if not isinstance(item, dict) or not item.get("path") or not item.get("exists"):
                continue
            candidate = Path(str(item["path"]))
            if candidate.is_file():
                return str(candidate)
    return None


def _project_cover(project: Path, refs: list[str]) -> str | None:
    # Prefer images that were intentionally exported as a project cover.
    for relative in (
        "previz/contact.jpg",
        "previz/multicam_grid.jpg",
        "delivery/cover.jpg",
        "delivery/contact.jpg",
        "output/cover_source.jpg",
        "output/contact.jpg",
    ):
        candidate = project / relative
        if candidate.is_file():
            return str(candidate)

    # Otherwise use the best available character reference.
    if refs:
        names = {ref: Path(ref).stem.lower() for ref in refs}
        for hint in ("face", "portrait", "head", "body"):
            for ref, stem in names.items():
                if hint in stem:
                    return str(project / ref)
        return str(project / refs[0])

    # Common contact-sheet names in older projects.
    for folder in ("previz", "delivery", "output", "qa"):
        base = project / folder
        if not base.is_dir():
            continue
        for pattern in ("*contact*", "*cover*"):
            for candidate in sorted(base.glob(pattern)):
                if candidate.is_file() and candidate.suffix.lower() in IMAGE_SUFFIXES:
                    return str(candidate)

    # Last resort: a frame from the newest completed shot.
    output = _manifest_output(project)
    if output:
        try:
            stamp = Path(output).stat().st_mtime_ns
        except OSError:
            stamp = 0
        return _video_thumb(output, f"cover_{project.name}_{stamp}")
    return None


def _project_meta(project: Path) -> dict[str, Any]:
    info: dict[str, Any] = {}
    info_path = project / "project.json"
    if info_path.is_file():
        try:
            raw = _read_json(info_path)
            if isinstance(raw, dict):
                info = raw
        except (OSError, ValueError, json.JSONDecodeError):
            info = {}
    shows = sorted(path.name for path in project.glob("show*.json") if path.is_file())
    prompts = sorted(f"prompts/{path.name}" for path in (project / "prompts").glob("*.txt")) if (project / "prompts").is_dir() else []
    shots_count = 0
    modes: set[str] = set()
    if shows:
        try:
            data = _read_json(project / shows[0])
            defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
            for shot in data.get("shots") or []:
                if not isinstance(shot, dict):
                    continue
                shots_count += 1
                mode = shot.get("mode") or defaults.get("mode")
                if mode:
                    modes.add(str(mode))
        except (OSError, ValueError, json.JSONDecodeError):
            pass
    refs = _project_refs(project)
    cover = _project_cover(project, refs)
    previz_manifests = []
    previz_dir = project / "previz"
    if previz_dir.is_dir():
        previz_manifests = sorted(
            f"previz/{path.name}" for path in previz_dir.glob("*.json")
            if path.is_file() and "manifest" in path.name.lower()
        )
    return {
        "name": project.name,
        "title": str(info.get("title") or project.name),
        "description": str(info.get("description") or ""),
        "status": str(info.get("status") or "active"),
        "created_by": str(info.get("created_by") or ""),
        "path": str(project),
        "shows": shows,
        "prompts": prompts,
        "default_show": "show.json" if "show.json" in shows else (shows[0] if shows else None),
        "cover": cover,
        "shots_count": shots_count,
        "modes": sorted(modes),
        "refs": refs,
        "previz_manifests": previz_manifests,
    }


def list_projects() -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = []
    if not PROJECTS_ROOT.is_dir():
        return projects
    for entry in sorted(PROJECTS_ROOT.iterdir(), key=lambda item: item.name.lower()):
        if not entry.is_dir():
            continue
        meta = _project_meta(entry)
        if not meta["shows"]:
            continue
        projects.append(meta)
    return projects


def project_detail(value: str) -> dict[str, Any]:
    return _project_meta(_project_dir(value))


def set_project_status(project: Path, status: str) -> None:
    path = project / "project.json"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            raw = _read_json(path)
            if isinstance(raw, dict):
                data = raw
        except (OSError, ValueError, json.JSONDecodeError):
            data = {}
    data.setdefault("title", project.name)
    data["status"] = status
    data["updated_at"] = _now()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_project_meta(value: str, body: dict[str, Any]) -> dict[str, Any]:
    project = _project_dir(value)
    path = project / "project.json"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            existing = _read_json(path)
            if isinstance(existing, dict):
                data = existing
        except (OSError, ValueError, json.JSONDecodeError):
            data = {}
    title = str(body.get("title") or "").strip()[:120]
    description = str(body.get("description") or "").strip()[:2000]
    data["title"] = title or project.name
    data["description"] = description
    data["updated_at"] = _now()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return _project_meta(project)


def show_detail(value: str) -> dict[str, Any]:
    path = Path(value).expanduser().resolve()
    project = _project_dir(str(path.parent))
    data = _read_json(_file_under(str(path), project, (".json",)))
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    run_shots: dict[str, Any] = {}
    manifest_path = project / "show_manifest.json"
    if manifest_path.is_file():
        try:
            manifest = _read_json(manifest_path)
            if isinstance(manifest.get("shots"), dict):
                run_shots = manifest["shots"]
        except (OSError, ValueError, json.JSONDecodeError):
            run_shots = {}
    project_cover = _first_existing(project, ("previz/contact.jpg", "previz/multicam_grid.jpg"))
    previz_contact = _first_existing(project, ("previz/contact.jpg", "previz/multicam_grid.jpg"))
    previz_video = _first_existing(project, ("previz/master.mp4",))
    if previz_video is None and (project / "previz").is_dir():
        masters = sorted((project / "previz").glob("*master*.mp4"))
        previz_video = str(masters[0]) if masters else None
    takes_data = _load_takes(project)
    shots = []
    for index, shot in enumerate(data.get("shots") or [], start=1):
        if not isinstance(shot, dict):
            continue
        shot_id = str(shot.get("id") or f"shot{index}")
        merged = {**defaults, **shot}
        run = run_shots.get(shot_id) if isinstance(run_shots.get(shot_id), dict) else {}
        output = None
        for item in run.get("outputs") or []:
            if isinstance(item, dict) and item.get("path") and item.get("exists") and Path(str(item["path"])).is_file():
                output = str(item["path"])
                break
        state = str(run.get("state") or ("success" if output else "idle"))
        take_items = [
            item for item in (takes_data.get("shots", {}).get(shot_id) or [])
            if isinstance(item, dict)
        ]
        accepted_take = next((item for item in take_items if item.get("accepted")), None)
        accepted_contact = None
        if accepted_take:
            accepted_output = str(accepted_take.get("output") or "")
            if accepted_output and Path(accepted_output).is_file():
                output = accepted_output
                state = "success"
                accepted_contact = str(accepted_take.get("contact") or "") or None
        refs = []
        for ref in shot.get("ref_images") or []:
            candidate = (project / str(ref)).resolve()
            if candidate.is_file():
                refs.append(str(candidate))
        thumbnail = None
        if accepted_contact and Path(accepted_contact).is_file():
            thumbnail = accepted_contact
        if thumbnail is None and output:
            try:
                stamp = Path(output).stat().st_mtime_ns
            except OSError:
                stamp = 0
            thumbnail = _video_thumb(output, f"{project.name}_{shot_id}_{stamp}")
        if thumbnail is None:
            thumbnail = previz_contact or (refs[0] if refs else project_cover)
        shots.append(
            {
                "id": shot_id,
                "prompt": shot.get("prompt"),
                "mode": merged.get("mode"),
                "template": merged.get("template"),
                "length": merged.get("length"),
                "seed": merged.get("seed"),
                "fps": merged.get("fps"),
                "resolution": merged.get("resolution"),
                "profile": merged.get("profile"),
                "steps": merged.get("steps"),
                "previz_shot": shot.get("previz_shot"),
                "ref_images": shot.get("ref_images") or [],
                "ref_audios": shot.get("ref_audios") or [],
                "white_model": shot.get("white_model"),
                "acceptance": shot.get("acceptance") or {},
                "status": state,
                "ok": run.get("ok"),
                "prompt_id": run.get("prompt_id"),
                "output": output,
                "thumbnail": thumbnail,
                "takes": take_items,
                "duration_s": round(float(merged.get("length") or 0) / float(merged.get("fps") or 24), 3),
                "assets": {
                    "ref_images": refs,
                    "previz_contact": previz_contact,
                    "previz_video": previz_video,
                },
            }
        )
    return {
        "path": str(path),
        "project": project.name,
        "project_path": str(project),
        "defaults": defaults,
        "previz_manifest": data.get("previz_manifest"),
        "cover": project_cover,
        "shots": shots,
    }


def _prompt_brief(project: Path, relative: str | None) -> str:
    if not relative:
        return ""
    path = project / relative
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    match = re.search(r"(?im)^\s*summary\s*[：:]\s*(.+)$", text)
    if match:
        text = match.group(1)
    else:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        text = lines[0] if lines else ""
    return re.sub(r"\s+", " ", text)[:260].rstrip()


def _manifest_output_entries(project: Path) -> dict[str, dict[str, Any]]:
    path = project / "show_manifest.json"
    if not path.is_file():
        return {}
    try:
        data = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return {}
    shots = data.get("shots")
    if not isinstance(shots, dict):
        return {}
    mapping: dict[str, dict[str, Any]] = {}
    for shot_id, run in shots.items():
        if not isinstance(run, dict):
            continue
        info: dict[str, Any] = {"shot_id": str(shot_id)}
        run_manifest = run.get("run_manifest")
        if run_manifest and Path(str(run_manifest)).is_file():
            try:
                run_data = _read_json(Path(str(run_manifest)))
            except (OSError, ValueError, json.JSONDecodeError):
                run_data = {}
            if isinstance(run_data, dict):
                info["references"] = [
                    str(Path(str(raw)).resolve())
                    for raw in run_data.get("reference_images") or []
                    if Path(str(raw)).is_file()
                ]
                info["reference_videos"] = [
                    str(Path(str(raw)).resolve())
                    for raw in run_data.get("reference_videos") or []
                    if Path(str(raw)).is_file()
                ]
                info["seed"] = run_data.get("seed")
                info["width"] = run_data.get("width")
                info["height"] = run_data.get("height")
                info["length"] = run_data.get("length")
                info["profile"] = run_data.get("profile")
                info["reference_mode"] = run_data.get("reference_mode")
        for key in ("seed", "width", "height", "length", "profile", "reference_mode"):
            if info.get(key) is None and run.get(key) is not None:
                info[key] = run.get(key)
        for item in run.get("outputs") or []:
            if not isinstance(item, dict) or not item.get("path") or not item.get("exists"):
                continue
            candidate = Path(str(item["path"]))
            if candidate.is_file():
                mapping[str(candidate.resolve())] = dict(info)
    return mapping


def project_assets(value: str) -> dict[str, Any]:
    project = _project_dir(value)
    meta = _project_meta(project)
    shots: list[dict[str, Any]] = []
    if meta["default_show"]:
        try:
            detail = show_detail(str(project / meta["default_show"]))
            shots = [shot for shot in detail.get("shots") or [] if isinstance(shot, dict)]
        except (OSError, ValueError, json.JSONDecodeError):
            shots = []

    assets: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    ref_by_path: dict[str, dict[str, Any]] = {}
    prompt_by_rel: dict[str, dict[str, Any]] = {}
    previz_ids: list[str] = []
    output_by_path: dict[str, dict[str, Any]] = {}

    def add_asset(
        asset_id: str,
        kind: str,
        name: str,
        path: Path,
        *,
        thumb: str | None = None,
        text: str | None = None,
        scope: str = "shot",
    ) -> dict[str, Any]:
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        asset = {
            "id": asset_id,
            "kind": kind,
            "name": name,
            "path": str(path),
            "thumb": thumb,
            "text": text,
            "scope": scope,
            "size": size,
            "used_by": [],
            "related_ids": [],
        }
        assets.append(asset)
        by_id[asset_id] = asset
        return asset

    for relative in meta["refs"]:
        path = project / relative
        asset = add_asset(f"reference:{relative}", "reference", path.name, path)
        ref_by_path[str(path.resolve())] = asset

    refs_dir = project / "refs"
    if refs_dir.is_dir():
        for path in sorted(refs_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".mp4", ".mov", ".webm"}:
                continue
            relative = f"refs/{path.name}"
            thumb = _video_thumb(str(path), f"refvideo_{project.name}_{path.stem}")
            asset = add_asset(f"reference:{relative}", "reference", path.name, path, thumb=thumb)
            ref_by_path[str(path.resolve())] = asset

    for relative in meta["prompts"]:
        path = project / relative
        asset = add_asset(
            f"prompt:{relative}",
            "prompt",
            path.name,
            path,
            text=_prompt_brief(project, relative),
        )
        prompt_by_rel[relative] = asset

    contact = _first_existing(project, ("previz/contact.jpg", "previz/multicam_grid.jpg"))
    previz_paths: list[str] = []
    if contact:
        previz_paths.append(contact)
    previz_dir = project / "previz"
    if previz_dir.is_dir():
        previz_paths.extend(str(path) for path in sorted(previz_dir.glob("*.mp4")) if path.is_file())
    for raw in previz_paths:
        path = Path(raw)
        relative = str(path.relative_to(project)).replace("\\", "/")
        thumb = contact
        if path.suffix.lower() == ".mp4" and not thumb:
            thumb = _video_thumb(str(path), f"previz_{project.name}_{path.stem}")
        asset = add_asset(
            f"previz:{relative}",
            "previz",
            path.name,
            path,
            thumb=thumb,
            scope="project",
        )
        previz_ids.append(asset["id"])

    output_entries = _manifest_output_entries(project)
    for shot in shots:
        output = shot.get("output")
        if output and Path(str(output)).is_file():
            output_entries.setdefault(
                str(Path(str(output)).resolve()),
                {"shot_id": str(shot.get("id") or "")},
            )

    for path_text, info in output_entries.items():
        path = Path(path_text)
        if not path.is_file():
            continue
        shot_id = str(info.get("shot_id") or "")
        thumb = _video_thumb(path_text, f"asset_{project.name}_{shot_id}_{path.name}")
        asset = add_asset(
            f"output:{path_text}",
            "output",
            path.name,
            path,
            thumb=thumb,
        )
        asset.update({
            "shot_id": shot_id,
            "seed": info.get("seed"),
            "width": info.get("width"),
            "height": info.get("height"),
            "length": info.get("length"),
            "profile": info.get("profile"),
            "reference_mode": info.get("reference_mode"),
        })
        output_by_path[path_text] = asset

    takes_data = _load_takes(project)
    take_assets_by_shot: dict[str, list[dict[str, Any]]] = {}
    for shot in shots:
        shot_id = str(shot.get("id") or "")
        if not shot_id:
            continue
        for index, take in enumerate(takes_data.get("shots", {}).get(shot_id) or []):
            if not isinstance(take, dict):
                continue
            output = str(take.get("output") or "")
            if not output or not Path(output).is_file():
                continue
            width = height = None
            resolution = str(take.get("resolution") or "")
            if "x" in resolution:
                try:
                    width, height = [int(part) for part in resolution.lower().split("x", 1)]
                except (TypeError, ValueError):
                    width = height = None
            thumb = take.get("contact") or _video_thumb(
                output,
                f"take_{project.name}_{shot_id}_{take.get('id')}",
            )
            asset = add_asset(
                f"take:{take.get('id')}",
                "output",
                f"{shot_id} · Take {index + 1}",
                Path(output),
                thumb=thumb,
            )
            asset.update({
                "shot_id": shot_id,
                "take_id": take.get("id"),
                "take_index": index + 1,
                "accepted": bool(take.get("accepted")),
                "seed": take.get("seed"),
                "width": width,
                "height": height,
                "length": take.get("length"),
                "profile": take.get("profile"),
                "reference_mode": take.get("mode"),
            })
            take_assets_by_shot.setdefault(shot_id, []).append(asset)

    if take_assets_by_shot:
        take_shots = set(take_assets_by_shot)
        assets[:] = [
            asset for asset in assets
            if not (
                asset.get("kind") == "output"
                and asset.get("shot_id") in take_shots
                and not str(asset.get("id", "")).startswith("take:")
            )
        ]
        by_id = {asset["id"]: asset for asset in assets}
        output_by_path = {
            path_text: asset for path_text, asset in output_by_path.items()
            if asset["id"] in by_id
        }

    # Build lineage: shot -> source assets, then asset -> used_by / related.
    shot_sources: dict[str, set[str]] = {}
    for shot in shots:
        shot_id = str(shot.get("id") or "")
        if not shot_id:
            continue
        source_ids: set[str] = set()
        prompt = shot.get("prompt")
        if prompt and prompt in prompt_by_rel:
            source_ids.add(prompt_by_rel[prompt]["id"])
        for raw in (shot.get("assets") or {}).get("ref_images") or []:
            asset = ref_by_path.get(str(Path(str(raw)).resolve()))
            if asset:
                source_ids.add(asset["id"])
        source_ids.update(previz_ids)
        for asset in assets:
            if asset.get("kind") == "output" and str(asset.get("shot_id") or "") == shot_id:
                source_ids.add(asset["id"])
        shot_sources[shot_id] = source_ids

    for shot_id, source_ids in shot_sources.items():
        for asset_id in source_ids:
            asset = by_id.get(asset_id)
            if not asset:
                continue
            if shot_id not in asset["used_by"]:
                asset["used_by"].append(shot_id)
            for related_id in source_ids:
                if related_id != asset_id and related_id not in asset["related_ids"]:
                    asset["related_ids"].append(related_id)

    # Outputs recorded in show_manifest may belong to shot variants that are
    # not in show.json (e.g. s01a/s01b). Their run manifests still carry the
    # exact reference images, so use those to build lineage.
    for path_text, info in output_entries.items():
        output_asset = output_by_path.get(path_text)
        if not output_asset:
            continue
        shot_id = str(info.get("shot_id") or "")
        source_ids: set[str] = {output_asset["id"]}
        for raw in (info.get("references") or []) + (info.get("reference_videos") or []):
            asset = ref_by_path.get(str(Path(str(raw)).resolve()))
            if asset:
                source_ids.add(asset["id"])
        prompt_relative = f"prompts/{shot_id}.txt"
        if prompt_relative in prompt_by_rel:
            source_ids.add(prompt_by_rel[prompt_relative]["id"])
        source_ids.update(previz_ids)
        for other_path, other_asset in output_by_path.items():
            if other_path != path_text and other_asset.get("shot_id") == shot_id:
                source_ids.add(other_asset["id"])
        for asset_id in source_ids:
            asset = by_id.get(asset_id)
            if not asset:
                continue
            if shot_id and shot_id not in asset["used_by"]:
                asset["used_by"].append(shot_id)
            for related_id in source_ids:
                if related_id != asset_id and related_id not in asset["related_ids"]:
                    asset["related_ids"].append(related_id)

    # A project-level previz is a source for every shot, even if a shot
    # does not override previz_shot explicitly.
    for previz_id in previz_ids:
        asset = by_id.get(previz_id)
        if not asset:
            continue
        for shot in shots:
            shot_id = str(shot.get("id") or "")
            if shot_id and shot_id not in asset["used_by"]:
                asset["used_by"].append(shot_id)

    for asset in assets:
        asset["used_by"].sort()
        asset["related_ids"] = [item for item in asset["related_ids"] if item in by_id]

    kind_rank = {"output": 0, "previz": 1, "reference": 2, "prompt": 3}
    assets.sort(key=lambda asset: (
        kind_rank.get(str(asset.get("kind") or ""), 9),
        0 if asset.get("accepted") else 1,
        str(asset.get("name") or ""),
    ))

    counts = {
        "all": len(assets),
        "reference": sum(1 for asset in assets if asset["kind"] == "reference"),
        "previz": sum(1 for asset in assets if asset["kind"] == "previz"),
        "output": sum(1 for asset in assets if asset["kind"] == "output"),
        "prompt": sum(1 for asset in assets if asset["kind"] == "prompt"),
    }

    outputs = [asset for asset in assets if asset["kind"] == "output"]
    previz_videos = [
        asset for asset in assets
        if asset["kind"] == "previz" and Path(asset["path"]).suffix.lower() == ".mp4"
    ]
    def asset_mtime(asset: dict[str, Any]) -> float:
        try:
            return Path(asset["path"]).stat().st_mtime
        except OSError:
            return 0.0

    hero = None
    accepted_take_asset = next(
        (asset for asset in outputs if asset.get("take_id") and asset.get("accepted")),
        None,
    )
    if accepted_take_asset:
        hero = {
            "asset_id": accepted_take_asset["id"],
            "kind": "video",
            "path": accepted_take_asset["path"],
            "poster": accepted_take_asset.get("thumb"),
            "label": accepted_take_asset["name"],
        }
    elif outputs:
        newest = max(outputs, key=asset_mtime)
        hero = {
            "asset_id": newest["id"],
            "kind": "video",
            "path": newest["path"],
            "poster": newest.get("thumb"),
            "label": newest["name"],
        }
    elif previz_videos:
        newest = previz_videos[-1]
        hero = {
            "asset_id": newest["id"],
            "kind": "video",
            "path": newest["path"],
            "poster": newest.get("thumb"),
            "label": newest["name"],
        }
    elif meta.get("cover"):
        hero = {
            "asset_id": next((asset["id"] for asset in assets if asset["path"] == meta["cover"]), None),
            "kind": "image",
            "path": meta["cover"],
            "poster": meta["cover"],
            "label": Path(meta["cover"]).name,
        }

    brief = meta.get("description") or ""
    if not brief:
        for shot in shots:
            brief = _prompt_brief(project, shot.get("prompt"))
            if brief:
                break

    return {
        "name": meta["name"],
        "title": meta.get("title") or meta["name"],
        "description": meta.get("description") or "",
        "path": meta["path"],
        "cover": meta.get("cover"),
        "shots_count": meta.get("shots_count") or 0,
        "modes": meta.get("modes") or [],
        "brief": brief,
        "hero": hero,
        "folders": counts,
        "assets": assets,
    }


def _build_command(
    project: Path,
    show_path: Path,
    shot_id: str,
    prompt_override: str | None = None,
    *,
    profile_override: str | None = None,
    steps_override: int | None = None,
    overrides: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    data = _read_json(show_path)
    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    shots = data.get("shots") if isinstance(data.get("shots"), list) else []
    shot = next((item for item in shots if isinstance(item, dict) and str(item.get("id")) == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in {show_path.name}")
    overrides = overrides or {}
    merged = {**defaults, **shot}
    for key in (
        "mode", "template", "resolution", "length", "seed", "fps", "profile", "steps",
        "ref_images", "ref_audios", "first_frame", "last_frame", "white_model",
    ):
        if key in overrides:
            merged[key] = overrides[key]

    prompt_value = prompt_override or overrides.get("prompt") or shot.get("prompt")
    if not prompt_value:
        raise ValueError(f"shot {shot_id} has no prompt file")
    prompt_path = _file_under(str(project / str(prompt_value)), project, (".txt", ".md"))

    template = merged.get("template") or "h3_c_t2va768"
    resolution = merged.get("resolution") or "1344x768"
    length = int(merged.get("length") or 124)
    seed = int(merged.get("seed") or 20261129)
    if "mode" in overrides and overrides.get("mode"):
        mode = str(overrides.get("mode"))
    elif "template" in overrides:
        mode = "ref2va" if "ref2va" in str(template).lower() else "t2v"
    else:
        mode = str(merged.get("mode") or ("ref2va" if "ref2va" in str(template).lower() else "t2v"))
    prefix = f"workbench_{_slug(project.name)}_{_slug(shot_id)}"

    command = [
        sys.executable,
        str(H3_GENERATE),
        "--workflow-template",
        str(template),
        "--prompt-file",
        str(prompt_path),
        "--component-set",
        "auto",
        "--resolution",
        str(resolution),
        "--length",
        str(length),
        "--seed",
        str(seed),
        "--comfyui",
        str(COMFYUI),
        "--output-dir",
        str(OUTPUT_DIR),
        "--run-root",
        str(project / "runs_workbench"),
        "--filename-prefix",
        prefix,
        "--queue-only",
        "--json",
    ]
    fps = merged.get("fps")
    if fps is not None:
        command.extend(["--fps", str(float(fps))])
    profile = profile_override if profile_override is not None else merged.get("profile")
    if profile_override:
        steps = steps_override
    else:
        steps = steps_override if steps_override is not None else merged.get("steps")
    if profile:
        command.extend(["--profile", str(profile)])
    if steps is not None:
        command.extend(["--steps", str(int(steps))])

    acceptance = shot.get("acceptance") if isinstance(shot.get("acceptance"), dict) else {}
    if acceptance.get("requires_audio") is True:
        command.extend(["--audio-policy", "require"])

    for value in merged.get("ref_images") or []:
        path = _file_under(str(project / str(value)), project)
        command.extend(["--ref-image", str(path)])
    for value in merged.get("ref_audios") or []:
        path = _file_under(str(project / str(value)), project)
        command.extend(["--ref-audio", str(path)])
    for key, flag in (("first_frame", "--first-frame"), ("last_frame", "--last-frame")):
        value = merged.get(key)
        if value:
            path = _file_under(str(project / str(value)), project)
            command.extend([flag, str(path)])

    if "previz_manifest" in overrides:
        previz_value = overrides.get("previz_manifest")
    elif "previz_manifest" in shot:
        previz_value = shot.get("previz_manifest")
    else:
        previz_value = merged.get("previz_manifest") or data.get("previz_manifest")
    previz_shot = overrides.get("previz_shot") if "previz_shot" in overrides else shot.get("previz_shot")
    if previz_value:
        manifest_path = _file_under(str(project / str(previz_value)), project, (".json",))
        command.extend(["--previz-manifest", str(manifest_path)])
        if previz_shot:
            command.extend(["--previz-shot", str(previz_shot)])
    else:
        white = merged.get("white_model") if isinstance(merged.get("white_model"), dict) else {}
        proxy = white.get("proxy")
        if proxy:
            proxy_path = _file_under(str(project / str(proxy)), project)
            command.extend(["--ref-video", str(proxy_path)])

    return command, {
        "project": str(project),
        "show": str(show_path),
        "shot_id": shot_id,
        "prompt": str(prompt_path),
        "mode": mode,
        "template": template,
        "resolution": resolution,
        "length": length,
        "seed": seed,
        "fps": float(fps) if fps is not None else 24.0,
        "profile": str(profile or ""),
        "steps": int(steps) if steps is not None else None,
    }


def _save_jobs() -> None:
    try:
        JOBS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with JOBS_LOCK:
            payload = json.dumps(JOBS, ensure_ascii=False, indent=2)
        temporary = JOBS_FILE.with_name(JOBS_FILE.name + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        temporary.replace(JOBS_FILE)
    except OSError:
        pass


def _update_show_manifest(job: dict[str, Any], state: str, **extra: Any) -> None:
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    project_value = meta.get("project")
    shot_id = meta.get("shot_id")
    if not project_value or not shot_id:
        return
    project = Path(str(project_value))
    path = project / "show_manifest.json"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            data = _read_json(path)
        except (OSError, ValueError, json.JSONDecodeError):
            data = {}
    if not isinstance(data.get("shots"), dict):
        data["shots"] = {}
    data["schema_version"] = 1
    data["project"] = project.name
    data["updated_at"] = _now()
    entry = data["shots"].get(str(shot_id)) if isinstance(data["shots"].get(str(shot_id)), dict) else {"id": str(shot_id)}
    entry.update({"id": str(shot_id), "state": state, "ok": state == "success", "updated_at": _now()})
    prompt_id = extra.get("prompt_id") or job.get("prompt_id")
    if prompt_id:
        entry["prompt_id"] = prompt_id
    output = extra.get("output") or job.get("output")
    if output:
        entry["outputs"] = [{"path": str(output), "exists": Path(str(output)).is_file(), "verified": True, "harness": "workbench"}]
    error = extra.get("error")
    if error:
        entry["error"] = str(error)
    if extra.get("error_kind"):
        entry["error_kind"] = str(extra["error_kind"])
    data["shots"][str(shot_id)] = entry
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _set_job(job: dict[str, Any], state: str, *, persist: bool = True, **extra: Any) -> None:
    with JOBS_LOCK:
        changed = job.get("state") != state
        job["state"] = state
        job.update(extra)
        job["updated_at"] = _now()
        if changed:
            job["log"].append({"at": _now(), "state": state})
    if persist or changed or state in TERMINAL_JOB_STATES:
        _save_jobs()
    if state in {"queued", "success", "failed", "cancelled", "interrupted"} and (
        changed or extra.get("output") or extra.get("error")
    ):
        _update_show_manifest(job, state, **extra)


def _make_contact(video_path: str, job_id: str) -> str | None:
    ffmpeg = COMFYUI / "ffmpeg.exe"
    if not ffmpeg.is_file() or not Path(video_path).is_file():
        return None
    output = PREVIEW_DIR / f"{job_id}.jpg"
    try:
        subprocess.run(
            [
                str(ffmpeg),
                "-y",
                "-loglevel",
                "error",
                "-i",
                video_path,
                "-vf",
                "fps=1,scale=480:-1,tile=5x1",
                "-frames:v",
                "1",
                str(output),
            ],
            capture_output=True,
            timeout=60,
            check=False,
        )
    except OSError:
        return None
    return str(output) if output.is_file() else None


def _status_command(prompt_id: str, manifest: str | None) -> list[str]:
    command = [
        sys.executable,
        str(H3_STATUS),
        "--prompt-id",
        str(prompt_id),
        "--output-dir",
        str(OUTPUT_DIR),
        "--comfyui",
        str(COMFYUI),
        "--json",
    ]
    if manifest:
        command.extend(["--run-manifest", str(manifest)])
    return command


def _query_status(prompt_id: str, manifest: str | None) -> dict[str, Any]:
    try:
        checked = subprocess.run(
            _status_command(prompt_id, manifest),
            capture_output=True,
            text=True,
            cwd=str(H3_STATUS.parent),
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"status check failed: {exc}") from exc
    try:
        data = json.loads(checked.stdout)
    except json.JSONDecodeError as exc:
        detail = (checked.stderr or checked.stdout or "no output")[-800:]
        raise RuntimeError(f"h3_status did not return JSON: {detail}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("h3_status returned a non-object JSON value")
    return data


def _finalize_success(
    job: dict[str, Any],
    job_id: str,
    video: dict[str, Any],
    *,
    outputs: list[dict[str, Any]] | None = None,
    elapsed: float | None = None,
) -> None:
    contact = _make_contact(str(video.get("path")), job_id)
    _set_job(
        job,
        "success",
        output=str(video.get("path")),
        contact=contact,
        outputs=outputs or [],
        error=None,
        error_kind=None,
        elapsed_seconds=round(elapsed if elapsed is not None else _job_elapsed_seconds(job), 1),
        finished_at=_now(),
    )
    _record_take(job)


def _finalize_failure(
    job: dict[str, Any],
    error: str,
    *,
    error_kind: str,
    outputs: list[dict[str, Any]] | None = None,
    elapsed: float | None = None,
) -> None:
    _set_job(
        job,
        "failed",
        error=str(error)[-2000:],
        error_kind=error_kind,
        outputs=outputs or [],
        elapsed_seconds=round(elapsed if elapsed is not None else _job_elapsed_seconds(job), 1),
        finished_at=_now(),
    )


def _monitor_job(
    job_id: str,
    prompt_id: str,
    manifest: str | None,
    *,
    started: float | None = None,
) -> None:
    job = JOBS.get(job_id)
    if job is None:
        return
    if started is None:
        started = time.monotonic() - _job_elapsed_seconds(job)
    last_persist = time.monotonic()
    interval = 3.0
    status_errors = 0

    while True:
        job = JOBS.get(job_id)
        if job is None:
            return
        if job.get("cancel_requested") or str(job.get("state") or "") == "cancelled":
            if str(job.get("state") or "") not in TERMINAL_JOB_STATES:
                _set_job(job, "cancelled", error=str(job.get("error") or "cancelled by user"), error_kind="cancelled")
            return

        elapsed = round(_job_elapsed_seconds(job), 1)
        timeout = _job_timeout_seconds(job)
        if elapsed > timeout:
            _comfy_cancel(prompt_id)
            _finalize_failure(
                job,
                f"timeout after {timeout // 60} minutes; requested ComfyUI interrupt. "
                "Retry with a faster profile or a smaller resolution.",
                error_kind="timeout",
                elapsed=elapsed,
            )
            return

        try:
            status = _query_status(prompt_id, manifest)
            status_errors = 0
        except RuntimeError as exc:
            status_errors += 1
            if status_errors >= 5:
                _comfy_cancel(prompt_id)
                _finalize_failure(
                    job,
                    f"status check failed {status_errors} times: {exc}. Requested ComfyUI interrupt.",
                    error_kind="status",
                    elapsed=elapsed,
                )
                return
            time.sleep(min(10.0, interval * 2))
            continue

        outputs = status.get("outputs") if isinstance(status.get("outputs"), list) else []
        if status.get("complete"):
            video = next(
                (
                    item for item in outputs
                    if item.get("has_video") and item.get("path") and item.get("exists")
                ),
                None,
            )
            if video is not None:
                _finalize_success(job, job_id, video, outputs=outputs, elapsed=elapsed)
                return
            state = str(status.get("state") or "")
            error = (
                status.get("verification_error")
                or status.get("error")
                or "generation completed without a video output"
            )
            _finalize_failure(
                job,
                str(error),
                error_kind="verification_failed" if state == "verification_failed" else "no_output",
                outputs=outputs,
                elapsed=elapsed,
            )
            return

        state = str(status.get("state") or "")
        visible = "queued" if "queue" in state else "queued_or_running"
        persist = time.monotonic() - last_persist >= 15
        _set_job(
            job,
            visible,
            elapsed_seconds=elapsed,
            outputs=outputs,
            persist=persist,
        )
        if persist:
            last_persist = time.monotonic()
        time.sleep(interval)
        interval = min(8.0, interval * 1.15)


def _run_job(job_id: str, command: list[str], meta: dict[str, Any]) -> None:
    job = JOBS.get(job_id)
    if job is None:
        return
    if job.get("cancel_requested") or str(job.get("state") or "") == "cancelled":
        _set_job(job, "cancelled", error="cancelled by user", error_kind="cancelled")
        return
    started = time.monotonic() - _job_elapsed_seconds(job)
    _set_job(job, "submitting", command=command, meta=meta, elapsed_seconds=round(_job_elapsed_seconds(job), 1))
    try:
        queued = subprocess.run(
            command,
            capture_output=True,
            text=True,
            cwd=str(H3_GENERATE.parent),
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        _set_job(job, "failed", error=f"submit failed: {exc}", error_kind="submit", elapsed_seconds=round(time.monotonic() - started, 1))
        return
    if queued.returncode != 0:
        _set_job(
            job,
            "failed",
            error=(queued.stderr or queued.stdout or "h3_generate failed")[-2000:],
            error_kind="submit",
            elapsed_seconds=round(time.monotonic() - started, 1),
        )
        return
    try:
        queued_data = json.loads(queued.stdout)
    except json.JSONDecodeError:
        _set_job(job, "failed", error="h3_generate did not return JSON", error_kind="submit", elapsed_seconds=round(time.monotonic() - started, 1))
        return
    if not queued_data.get("ok", True):
        _set_job(job, "failed", error=str(queued_data.get("error") or "submit rejected"), error_kind="submit", elapsed_seconds=round(time.monotonic() - started, 1))
        return
    prompt_id = queued_data.get("prompt_id")
    manifest = queued_data.get("run_manifest")
    if not prompt_id:
        _set_job(job, "failed", error="no prompt_id returned", error_kind="submit", elapsed_seconds=round(time.monotonic() - started, 1))
        return
    if job.get("cancel_requested"):
        _comfy_cancel(str(prompt_id))
        _set_job(job, "cancelled", error="cancelled by user", error_kind="cancelled", prompt_id=prompt_id)
        return
    _set_job(job, "queued", prompt_id=prompt_id, run_manifest=manifest, elapsed_seconds=round(time.monotonic() - started, 1))
    _monitor_job(job_id, str(prompt_id), str(manifest) if manifest else None, started=started)


def _cancel_job(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            raise ValueError(f"job not found: {job_id}")
        if str(job.get("state") or "") in TERMINAL_JOB_STATES:
            return {"job": job, "comfyui_cancelled": False, "warning": "任务已经结束，不需要取消"}
        job["cancel_requested"] = True
        prompt_id = str(job.get("prompt_id") or "")
    _set_job(
        job,
        "cancelled",
        error="cancelled by user",
        error_kind="cancelled",
        elapsed_seconds=round(_job_elapsed_seconds(job), 1),
        finished_at=_now(),
    )
    if not prompt_id:
        return {"job": job, "comfyui_cancelled": False, "warning": "任务尚未入队，已标记取消"}
    ok, warning = _comfy_cancel(prompt_id)
    return {
        "job": job,
        "comfyui_cancelled": ok,
        "warning": warning or ("" if ok else "无法中断 ComfyUI；请在 ComfyUI 里停止，或重启 ComfyUI"),
    }


def _reconcile_jobs() -> None:
    """Recover jobs whose monitor thread died with a previous workbench process."""
    snapshot = list(JOBS.values())
    for job in snapshot:
        job_id = str(job.get("id") or "")
        state = str(job.get("state") or "")
        if state in TERMINAL_JOB_STATES:
            continue
        if state in {"verification_failed", "error", "watch_timeout"}:
            _finalize_failure(
                job,
                str(job.get("error") or state),
                error_kind="verification_failed" if state == "verification_failed" else state,
                elapsed=job.get("elapsed_seconds"),
            )
            continue
        prompt_id = str(job.get("prompt_id") or "")
        if not prompt_id:
            _set_job(
                job,
                "interrupted",
                error="工作台重启时任务还没有拿到 ComfyUI prompt_id；请用原参数重试",
                error_kind="restart",
                elapsed_seconds=round(_job_elapsed_seconds(job), 1),
                finished_at=_now(),
            )
            continue
        if job.get("cancel_requested"):
            _comfy_cancel(prompt_id)
            _set_job(job, "cancelled", error="cancelled by user", error_kind="cancelled")
            continue
        manifest = str(job.get("run_manifest") or "") or None
        try:
            status = _query_status(prompt_id, manifest)
        except RuntimeError as exc:
            _set_job(
                job,
                "interrupted",
                error=f"工作台重启，无法确认任务状态：{exc}。如果 ComfyUI 仍在跑，请等它结束或在 ComfyUI 里停止。",
                error_kind="restart_unconfirmed",
                elapsed_seconds=round(job.get("elapsed_seconds") or _job_elapsed_seconds(job), 1),
            )
            continue
        outputs = status.get("outputs") if isinstance(status.get("outputs"), list) else []
        if status.get("complete"):
            video = next(
                (
                    item for item in outputs
                    if item.get("has_video") and item.get("path") and item.get("exists")
                ),
                None,
            )
            if video is not None:
                _finalize_success(
                    job,
                    job_id,
                    video,
                    outputs=outputs,
                    elapsed=job.get("elapsed_seconds") or _job_elapsed_seconds(job),
                )
            else:
                _finalize_failure(
                    job,
                    str(status.get("verification_error") or status.get("error") or "generation completed without a video output"),
                    error_kind="verification_failed" if status.get("state") == "verification_failed" else "no_output",
                    outputs=outputs,
                    elapsed=job.get("elapsed_seconds"),
                )
            continue
        queue = _comfy_queue_ids()
        if queue is None:
            _set_job(
                job,
                "interrupted",
                error="工作台重启且无法连接 ComfyUI，任务状态未确认；请检查 ComfyUI 后用原参数重试",
                error_kind="restart_unconfirmed",
                elapsed_seconds=round(job.get("elapsed_seconds") or _job_elapsed_seconds(job), 1),
            )
            continue
        running, pending = queue
        if prompt_id in running or prompt_id in pending:
            threading.Thread(
                target=_monitor_job,
                args=(job_id, prompt_id, manifest),
                daemon=True,
            ).start()
            continue
        _set_job(
            job,
            "interrupted",
            error="ComfyUI 队列和历史里都没有这条任务；它可能在重启时丢失了。请用原参数重试。",
            error_kind="restart_lost",
            elapsed_seconds=round(job.get("elapsed_seconds") or _job_elapsed_seconds(job), 1),
            finished_at=_now(),
        )


def _start_job(
    project: Path,
    show_path: Path,
    shot_id: str,
    prompt_override: str | None = None,
    *,
    profile_override: str | None = None,
    steps_override: int | None = None,
    overrides: dict[str, Any] | None = None,
    retry_of: str | None = None,
    take_source: str | None = None,
) -> dict[str, Any]:
    _ensure_queue_available()
    command, meta = _build_command(
        project,
        show_path,
        shot_id,
        prompt_override,
        profile_override=profile_override,
        steps_override=steps_override,
        overrides=overrides,
    )
    try:
        set_project_status(project, "active")
    except OSError:
        pass
    job_id = uuid.uuid4().hex[:12]
    job = {
        "id": job_id,
        "name": "",
        "state": "starting",
        "created_at": _now(),
        "updated_at": _now(),
        "elapsed_seconds": 0,
        "log": [],
        "outputs": [],
    }
    if retry_of:
        job["retry_of"] = retry_of
    if take_source:
        job["take_source"] = take_source
    with JOBS_LOCK:
        JOBS[job_id] = job
    _save_jobs()
    threading.Thread(target=_run_job, args=(job_id, command, meta), daemon=True).start()
    return job


def _retry_job(job_id: str, profile_override: str | None = "fast") -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            raise ValueError(f"job not found: {job_id}")
        if str(job.get("state") or "") in ACTIVE_JOB_STATES:
            raise QueueBusy("任务还在运行/排队，先等它结束或取消它。")
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    project = _project_dir(str(meta.get("project") or ""))
    show_path = _file_under(str(meta.get("show") or ""), project, (".json",))
    shot_id = str(meta.get("shot_id") or "")
    if not shot_id:
        raise ValueError("这条任务没有镜头 id，无法重试")
    new_job = _start_job(
        project,
        show_path,
        shot_id,
        profile_override=profile_override or None,
        retry_of=job_id,
    )
    return new_job


TAKES_FILE = "takes.json"


def _relative_under(project: Path, value: Any) -> str | None:
    if not value:
        return None
    try:
        project = project.resolve()
        path = Path(str(value)).expanduser()
        if not path.is_absolute():
            path = project / path
        path = path.resolve()
        if path != project and project not in path.parents:
            return None
        return path.relative_to(project).as_posix()
    except (OSError, ValueError):
        return None


def _load_takes(project: Path) -> dict[str, Any]:
    path = project / TAKES_FILE
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            raw = _read_json(path)
            if isinstance(raw, dict):
                data = raw
        except (OSError, ValueError, json.JSONDecodeError):
            data = {}
    if not isinstance(data.get("shots"), dict):
        data["shots"] = {}
    if not isinstance(data.get("deleted"), list):
        data["deleted"] = []
    data["schema_version"] = 1
    data["project"] = project.name
    return data


def _save_takes(project: Path, data: dict[str, Any]) -> None:
    data["schema_version"] = 1
    data["project"] = project.name
    data["updated_at"] = _now()
    path = project / TAKES_FILE
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _command_value(command: list[Any], flag: str) -> str | None:
    values = [str(item) for item in command]
    try:
        return values[values.index(flag) + 1]
    except (ValueError, IndexError):
        return None


def _command_values(command: list[Any], flag: str) -> list[str]:
    values = [str(item) for item in command]
    found: list[str] = []
    for index, item in enumerate(values):
        if item == flag and index + 1 < len(values):
            found.append(values[index + 1])
    return found


def _take_from_job(job: dict[str, Any]) -> dict[str, Any] | None:
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    project_value = meta.get("project")
    shot_id = str(meta.get("shot_id") or "")
    if not project_value or not shot_id:
        return None
    project = Path(str(project_value)).resolve()
    if not project.is_dir():
        return None

    manifest: dict[str, Any] = {}
    manifest_path = job.get("run_manifest")
    if manifest_path and Path(str(manifest_path)).is_file():
        try:
            manifest = _read_json(Path(str(manifest_path)))
        except (OSError, ValueError, json.JSONDecodeError):
            manifest = {}

    output = str(job.get("output") or "")
    if not output:
        for item in manifest.get("outputs") or []:
            if isinstance(item, dict) and item.get("path"):
                output = str(item["path"])
                if item.get("exists", True):
                    break
    if not output:
        return None

    command = job.get("command") if isinstance(job.get("command"), list) else []
    prompt_path = manifest.get("prompt_path") or meta.get("prompt")
    prompt_rel = _relative_under(project, prompt_path)
    prompt_sha = manifest.get("prompt_sha256")

    refs: list[str] = []
    raw_refs = manifest.get("reference_images")
    if not isinstance(raw_refs, list) or not raw_refs:
        raw_refs = _command_values(command, "--ref-image")
    for value in raw_refs:
        relative = _relative_under(project, value)
        if relative:
            refs.append(relative)

    previz_manifest = manifest.get("previz_manifest")
    previz_shot = manifest.get("previz_shot")
    if not previz_manifest:
        previz_manifest = _command_value(command, "--previz-manifest")
    if not previz_shot:
        previz_shot = _command_value(command, "--previz-shot")
    previz_rel = _relative_under(project, previz_manifest)

    white_model = None
    proxy = _command_value(command, "--ref-video")
    proxy_rel = _relative_under(project, proxy)
    if proxy_rel:
        white_model = {"proxy": proxy_rel, "version": "reference_video"}

    width = manifest.get("width")
    height = manifest.get("height")
    resolution = f"{int(width)}x{int(height)}" if width and height else meta.get("resolution")
    template = str(meta.get("template") or _command_value(command, "--workflow-template") or "")
    mode = str(meta.get("mode") or ("ref2va" if "ref2va" in template.lower() else "t2v"))
    steps = manifest.get("steps")
    if steps is None:
        steps = meta.get("steps")
    take = {
        "id": f"take_{job.get('id')}",
        "job_id": str(job.get("id") or ""),
        "shot_id": shot_id,
        "show": _relative_under(project, meta.get("show")),
        "created_at": job.get("created_at"),
        "finished_at": job.get("finished_at") or job.get("updated_at"),
        "output": output,
        "exists": Path(output).is_file(),
        "contact": job.get("contact"),
        "elapsed_seconds": job.get("elapsed_seconds"),
        "prompt": prompt_rel,
        "prompt_sha256": prompt_sha,
        "seed": manifest.get("seed", meta.get("seed")),
        "mode": mode,
        "template": template,
        "profile": str(manifest.get("profile") or meta.get("profile") or ""),
        "steps": steps,
        "resolution": resolution,
        "length": manifest.get("length", meta.get("length")),
        "fps": manifest.get("fps", meta.get("fps")),
        "ref_images": refs,
        "previz_manifest": previz_rel,
        "previz_shot": previz_shot,
        "white_model": white_model,
        "label": "",
        "accepted": False,
    }
    return take


def _upsert_take(data: dict[str, Any], take: dict[str, Any]) -> bool:
    if take.get("id") in (data.get("deleted") or []):
        return False
    shots = data.setdefault("shots", {})
    shot_id = str(take.get("shot_id") or "")
    if not shot_id:
        return False
    items = shots.get(shot_id) if isinstance(shots.get(shot_id), list) else []
    existing = next((item for item in items if isinstance(item, dict) and item.get("id") == take.get("id")), None)
    if existing is None:
        items.append(take)
        shots[shot_id] = items
        return True
    changed = False
    for key, value in take.items():
        if key in {"accepted", "label"}:
            continue
        if existing.get(key) != value:
            existing[key] = value
            changed = True
    return changed


def _record_take(job: dict[str, Any]) -> None:
    take = _take_from_job(job)
    if take is None:
        return
    project = Path(str((job.get("meta") or {}).get("project"))).resolve()
    with TAKES_LOCK:
        data = _load_takes(project)
        if _upsert_take(data, take):
            _save_takes(project, data)


def _sync_project_takes(project: Path, *, persist: bool = True) -> dict[str, Any]:
    with TAKES_LOCK:
        data = _load_takes(project)
        changed = False
        with JOBS_LOCK:
            jobs = list(JOBS.values())
        for job in jobs:
            if str(job.get("state") or "") != "success":
                continue
            meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
            if Path(str(meta.get("project") or "")).resolve() != project.resolve():
                continue
            take = _take_from_job(job)
            if take is not None and _upsert_take(data, take):
                changed = True
        if changed and persist:
            _save_takes(project, data)
        return data


def _sync_all_takes() -> None:
    if not PROJECTS_ROOT.is_dir():
        return
    for project in PROJECTS_ROOT.iterdir():
        if not project.is_dir():
            continue
        try:
            _sync_project_takes(project, persist=True)
        except (OSError, ValueError, json.JSONDecodeError):
            continue


def takes_for_project(project_value: str) -> dict[str, Any]:
    project = _project_dir(project_value)
    return _sync_project_takes(project, persist=True)


def accept_take(project_value: str, shot_id: str, take_id: str, accepted: bool = True) -> dict[str, Any]:
    project = _project_dir(project_value)
    with TAKES_LOCK:
        data = _load_takes(project)
        items = data.get("shots", {}).get(shot_id) if isinstance(data.get("shots", {}).get(shot_id), list) else []
        target = next((item for item in items if isinstance(item, dict) and item.get("id") == take_id), None)
        if target is None:
            raise ValueError(f"take not found: {take_id}")
        for item in items:
            if not isinstance(item, dict):
                continue
            if accepted and item.get("id") != take_id:
                item["accepted"] = False
                item.pop("accepted_at", None)
        target["accepted"] = bool(accepted)
        if accepted:
            target["accepted_at"] = _now()
        else:
            target.pop("accepted_at", None)
        _save_takes(project, data)
        return {"shot_id": shot_id, "takes": items}


def _delete_take_file(path_value: Any, allowed_root: Path) -> bool:
    if not path_value:
        return False
    try:
        path = Path(str(path_value)).expanduser().resolve()
        allowed_root = allowed_root.resolve()
        if path == allowed_root or allowed_root not in path.parents:
            return False
        if path.is_file():
            path.unlink()
            return True
    except OSError:
        return False
    return False


def delete_take(
    project_value: str,
    shot_id: str,
    take_id: str,
    *,
    delete_file: bool = False,
) -> dict[str, Any]:
    project = _project_dir(project_value)
    with TAKES_LOCK:
        data = _load_takes(project)
        items = data.get("shots", {}).get(shot_id) if isinstance(data.get("shots", {}).get(shot_id), list) else []
        target = next((item for item in items if isinstance(item, dict) and item.get("id") == take_id), None)
        if target is None:
            raise ValueError(f"take not found: {take_id}")
        items = [item for item in items if not (isinstance(item, dict) and item.get("id") == take_id)]
        data["shots"][shot_id] = items
        deleted = data.setdefault("deleted", [])
        if take_id not in deleted:
            deleted.append(take_id)
        deleted_output = _delete_take_file(target.get("output"), OUTPUT_DIR) if delete_file else False
        deleted_contact = _delete_take_file(target.get("contact"), PREVIEW_DIR) if delete_file else False
        _save_takes(project, data)
        return {
            "shot_id": shot_id,
            "takes": items,
            "deleted": take_id,
            "deleted_output": deleted_output,
            "deleted_contact": deleted_contact,
        }


def rerun_take(project_value: str, shot_id: str, take_id: str, seed: int | None = None) -> dict[str, Any]:
    project = _project_dir(project_value)
    data = _load_takes(project)
    items = data.get("shots", {}).get(shot_id) if isinstance(data.get("shots", {}).get(shot_id), list) else []
    take = next((item for item in items if isinstance(item, dict) and item.get("id") == take_id), None)
    if take is None:
        raise ValueError(f"take not found: {take_id}")
    prompt_rel = take.get("prompt")
    prompt_path = (project / str(prompt_rel)) if prompt_rel else None
    if prompt_path is not None and not prompt_path.is_file():
        prompt_rel = None
    detail = project_detail(str(project))
    show_rel = take.get("show") or detail.get("default_show")
    if not show_rel:
        raise ValueError("项目没有 show 合同")
    show_path = _file_under(str(project / str(show_rel)), project, (".json",))
    new_seed = int(seed) if seed is not None else random.randint(1, 2_000_000_000)
    overrides = {
        "mode": take.get("mode"),
        "template": take.get("template"),
        "resolution": take.get("resolution"),
        "length": take.get("length"),
        "seed": new_seed,
        "fps": take.get("fps"),
        "profile": take.get("profile") or None,
        "steps": take.get("steps"),
        "ref_images": take.get("ref_images") or [],
        "previz_manifest": take.get("previz_manifest"),
        "previz_shot": take.get("previz_shot"),
        "white_model": take.get("white_model"),
    }
    return _start_job(
        project,
        show_path,
        shot_id,
        prompt_rel,
        overrides=overrides,
        take_source=take_id,
    )


def _next_shot_id(shots: list[dict[str, Any]]) -> str:
    existing = {str(shot.get("id") or "") for shot in shots if isinstance(shot, dict)}
    numbers = [int(match.group(1)) for item in existing for match in [re.fullmatch(r"s(\d+)", item)] if match]
    index = max(numbers, default=0) + 1
    while f"s{index:02d}" in existing:
        index += 1
    return f"s{index:02d}"


def _extract_chain_reference(video_path: str, project: Path, shot_id: str, frames: int = 20) -> str:
    ffmpeg = COMFYUI / "ffmpeg.exe"
    if not ffmpeg.is_file():
        raise ValueError(f"ffmpeg not found: {ffmpeg}")
    if not Path(video_path).is_file():
        raise ValueError(f"source video not found: {video_path}")
    previz_dir = project / "previz"
    previz_dir.mkdir(parents=True, exist_ok=True)
    target = previz_dir / f"chain_{_slug(shot_id)}_{uuid.uuid4().hex[:6]}_last{frames}.mp4"
    command = [
        str(ffmpeg), "-y", "-loglevel", "error",
        "-sseof", "-1", "-i", video_path,
        "-an", "-vf", "fps=24", "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(target),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    if completed.returncode != 0 or not target.is_file():
        target.unlink(missing_ok=True)
        detail = (completed.stderr or completed.stdout or "ffmpeg failed")[-1200:]
        raise ValueError(f"failed to extract chain reference: {detail}")
    return str(target.relative_to(project)).replace("\\", "/")


def chain_shot(
    project_value: str,
    show_value: str,
    shot_id: str,
    *,
    take_id: str | None = None,
    idea: str | None = None,
) -> dict[str, Any]:
    project = _project_dir(project_value)
    show_path = _file_under(show_value, project, (".json",))
    data = _read_json(show_path)
    shots = data.get("shots") if isinstance(data.get("shots"), list) else []
    shot = next((item for item in shots if isinstance(item, dict) and str(item.get("id")) == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in {show_path.name}")

    takes_data = _load_takes(project)
    candidates = [
        item for item in (takes_data.get("shots", {}).get(shot_id) or [])
        if isinstance(item, dict)
    ]
    take = next((item for item in candidates if item.get("id") == take_id), None) if take_id else None
    if take is None:
        take = next((item for item in candidates if item.get("accepted")), None)
    if take is None and candidates:
        take = candidates[-1]

    source_output = str((take or {}).get("output") or shot.get("output") or "")
    if not source_output:
        raise ValueError("这个镜头还没有成功产出，先出片再接下一镜")
    prompt_rel = str((take or {}).get("prompt") or shot.get("prompt") or "")
    source_prompt = project / prompt_rel if prompt_rel else None
    source_text = ""
    if source_prompt is not None and source_prompt.is_file():
        source_text = source_prompt.read_text(encoding="utf-8")

    fps = float((take or {}).get("fps") or shot.get("fps") or 24)
    try:
        length = int((take or {}).get("length") or shot.get("length") or 124)
    except (TypeError, ValueError):
        length = 124
    duration = length / fps if fps else length / 24
    if idea and idea.strip():
        prompt_text = _agent_prompt_skeleton(
            idea.strip(), duration, "ref2va", has_ref_video=True
        )
    elif source_text:
        prompt_text = source_text
    else:
        prompt_text = _agent_prompt_skeleton(
            "Continue the action from the previous shot; keep the same subject, costume and location.",
            duration,
            "ref2va",
            has_ref_video=True,
        )

    new_id = _next_shot_id(shots)
    prompts_dir = project / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    prompt_name = f"{new_id}.txt"
    if (prompts_dir / prompt_name).exists():
        prompt_name = f"{new_id}_{uuid.uuid4().hex[:6]}.txt"
    (prompts_dir / prompt_name).write_text(prompt_text, encoding="utf-8")

    chain_reference = _extract_chain_reference(source_output, project, shot_id)
    refs = []
    raw_refs = (take or {}).get("ref_images") or shot.get("ref_images") or []
    for value in raw_refs:
        if (project / str(value)).is_file():
            refs.append(str(value))
    resolution = (take or {}).get("resolution") or shot.get("resolution") or "1344x768"
    profile = (take or {}).get("profile") or shot.get("profile") or ""
    new_shot: dict[str, Any] = {
        "id": new_id,
        "prompt": f"prompts/{prompt_name}",
        "mode": "ref2va",
        "template": "h3_c_ref2va768",
        "length": length,
        "seed": random.randint(1, 2_000_000_000),
        "fps": fps,
        "resolution": resolution,
        "ref_images": refs,
        "ref_audios": [],
        "first_frame": None,
        "last_frame": None,
        # Explicit null prevents inheriting a show-level previz manifest; this
        # shot must use the last-20-frame chain video instead.
        "previz_manifest": None,
        "previz_shot": None,
        "white_model": {"proxy": chain_reference, "version": "chain_last20"},
        "acceptance": shot.get("acceptance") or {"requires_audio": True, "requires_dialogue": False},
        "chain_source": {
            "shot_id": shot_id,
            "take_id": (take or {}).get("id"),
            "frames": 20,
        },
    }
    if profile:
        new_shot["profile"] = profile
    shots.append(new_shot)
    data["shots"] = shots
    show_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        set_project_status(project, "active")
    except OSError:
        pass
    return {
        "show": show_detail(str(show_path)),
        "shot_id": new_id,
        "source_shot": shot_id,
        "source_take": (take or {}).get("id"),
        "chain_reference": chain_reference,
    }



def _agent_prompt_skeleton(
    idea: str,
    duration: float,
    mode: str,
    *,
    has_ref_video: bool = False,
    camera_phrase: str = "",
) -> str:
    """Six-field H3 skeleton with the reference roles kept separate.

    When a previz video is attached, the video owns camera, blocking and
    timing; the images own identity; the words own action, materials and light.
    Without a video, the generic camera line is all we have.
    """
    ref_line = (
        "<Picture 1> and <Picture 2> are identity and costume references. "
        "They define identity and costume only: do not copy their pose, framing, background or lighting."
        if mode == "ref2va"
        else ""
    )
    contract = (
        "The reference video is a low-resolution, badly compressed copy of this same shot: "
        "its blocks and blur are compression damage, not scene content. Recover its camera move, "
        "framing, timing and blocking exactly, and rebuild the place as a real, lived-in location; "
        "the grey shapes in it are only rough stand-ins. "
        "Keep the reference framing exactly: do not reframe, crop or zoom; keep the same subject "
        "size and screen position throughout. "
        if has_ref_video
        else ""
    )
    if has_ref_video:
        camera_line = f"Camera: {camera_phrase} " if camera_phrase else ""
        retention_extra = (
            " Camera movement, cuts, timing and blocking come from the reference video; "
            "its grey shapes and stiff poses are stand-ins only."
        )
    else:
        camera_line = (
            "The camera is a three-quarter view at chest height, 35mm lens, deep focus, "
            "with a slow push-in. "
        )
        retention_extra = ""
    idea_text = idea.rstrip(" .")
    subject_tail = f" {ref_line}" if ref_line else ""
    return (
        f"subject_definitions: {idea_text}.{subject_tail} There is exactly one visible subject unless the idea explicitly requires more.\n"
        f"summary: {idea_text}\n"
        "retention_analysis: Keep the subject's face, hair, costume, materials and body proportions consistent. "
        "Only facial expression, limb position, torso rotation and screen position change. "
        "No extra cast, no costume change, no duplicate limbs."
        f"{retention_extra}\n"
        f"detailed_description: The integrated_multimodal_description is a single continuous {duration:g}-second medium shot. "
        f"{idea_text}. {contract}{camera_line}"
        "Natural motion, clear cause and effect, stable exposure and white balance, no text or watermark.\n"
        "overall_soundscape: Natural ambience and physical sounds that match the action; no dialogue unless explicitly requested.\n"
        "non_diegetic_music: Sparse ambient score, low in the mix.\n"
    )


def _agent_compile(
    project: Path,
    body: dict[str, Any],
    *,
    show_name: str = "show_agent.json",
    prompt_name: str = "agent01.txt",
    shot_id: str = "agent01",
) -> dict[str, Any]:
    idea = str(body.get("idea") or "").strip()
    prompt_override = str(body.get("prompt") or "").strip()
    if not idea and not prompt_override:
        raise ValueError("至少写一个想法，或直接给一份提示词")

    refs: list[str] = []
    for value in body.get("ref_images") or []:
        path = _file_under(str(project / str(value)), project, (".png", ".jpg", ".jpeg", ".webp"))
        refs.append(str(path.relative_to(project)).replace("\\", "/"))

    previz_value = str(body.get("previz_manifest") or "").strip()
    previz_path = _file_under(str(project / previz_value), project, (".json",)) if previz_value else None

    duration = float(body.get("duration_s") or 5)
    aspect = str(body.get("aspect") or "16:9")
    quality = str(body.get("quality") or "standard")
    if aspect not in {"16:9", "9:16"}:
        raise ValueError("aspect must be 16:9 or 9:16")
    if quality not in {"fast", "standard", "high"}:
        raise ValueError("quality must be fast, standard or high")

    length = 362 if duration >= 15 else 244 if duration >= 10 else 124
    if aspect == "9:16":
        width, height = (352, 640) if quality == "fast" else (768, 1344)
    else:
        width, height = (640, 352) if quality == "fast" else (1344, 768)

    mode = "ref2va" if (previz_path or refs) else "t2v"
    template = "h3_c_ref2va768" if mode == "ref2va" else "h3_c_t2va768"
    profile = {"fast": "fast", "standard": "balanced", "high": "quality"}[quality]
    seed = int(body.get("seed") or 20261129)

    camera_phrase = ""
    if previz_path is not None:
        try:
            camera_phrase = describe_manifest(previz_path).get("phrase_short") or ""
        except ValueError:
            camera_phrase = ""
    prompt_text = prompt_override or (
        idea
        if "subject_definitions:" in idea
        else _agent_prompt_skeleton(
            idea,
            length / 24.0,
            mode,
            has_ref_video=previz_path is not None,
            camera_phrase=camera_phrase,
        )
    )
    prompts_dir = project / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    prompt_rel = f"prompts/{prompt_name}"
    (project / prompt_rel).write_text(prompt_text, encoding="utf-8")

    previz_rel = None
    previz_shot = None
    white_model = None
    if previz_path is not None:
        previz_rel = str(previz_path.relative_to(project)).replace("\\", "/")
        manifest = _read_json(previz_path)
        manifest_shots = manifest.get("shots") if isinstance(manifest.get("shots"), list) else []
        previz_shot = str((manifest_shots[0] or {}).get("shot_id") or "s01") if manifest_shots else "s01"
        videos = sorted((project / "previz").glob("*.mp4")) if (project / "previz").is_dir() else []
        # white_model.source is the clean master for provenance; never the
        # blurmove reference, which is the proxy the submit resolves to.
        master = next((path for path in videos if "master" in path.name.lower()), None)
        if master is None:
            master = next((path for path in videos if "reference" not in path.name.lower()), None)
        if master is not None:
            white_model = {
                "source": str(master.relative_to(project)).replace("\\", "/"),
                "version": "agent_previz_v1",
            }

    shot: dict[str, Any] = {
        "id": shot_id,
        "prompt": prompt_rel,
        "mode": mode,
        "template": template,
        "length": length,
        "seed": seed,
        "ref_images": refs,
        "ref_audios": [],
        "first_frame": None,
        "last_frame": None,
        "white_model": white_model,
        "acceptance": {
            "requires_audio": True,
            "requires_dialogue": False,
            "min_action_events": 0,
            "notes": "Agent Mode compiled from a brief; review the prompt before submitting.",
        },
    }
    if profile:
        shot["profile"] = profile
    show: dict[str, Any] = {
        "schema_version": 1,
        "project": project.name,
        "deliverable": {
            "duration_seconds": round(length / 24.0, 3),
            "aspect": aspect,
            "resolution": f"{width}x{height}",
            "fps": 24,
            "audio": "native",
            "subtitles": None,
            "delivery_dir": "%USERPROFILE%/Downloads",
            "cover": False,
        },
        "defaults": {
            "mode": mode,
            "template": template,
            "component_set": "auto",
            "length": length,
            "fps": 24,
            "seed": seed,
            "resolution": f"{width}x{height}",
        },
        "shots": [shot],
    }
    if profile:
        show["defaults"]["profile"] = profile
    if previz_rel:
        show["previz_manifest"] = previz_rel
        shot["previz_shot"] = previz_shot

    show_path = project / show_name
    show_path.write_text(json.dumps(show, ensure_ascii=False, indent=2), encoding="utf-8")

    reasons = []
    if previz_rel:
        reasons.append(f"检测到 previz → Ref2VA（{previz_shot}）")
    if refs:
        reasons.append(f"检测到 {len(refs)} 张参考图 → Ref2VA")
    if not previz_rel and not refs:
        reasons.append("没有参考图/previz → T2V")
    reasons.append(f"{duration:g}s → {length} 请求帧")
    reasons.append(f"{quality} → {width}x{height}" + (f" + profile {profile}" if profile else ""))
    return {
        "show": show_detail(str(show_path)),
        "decision": {
            "mode": mode,
            "template": template,
            "resolution": f"{width}x{height}",
            "length": length,
            "duration_s": round(length / 24.0, 3),
            "quality": quality,
            "profile": profile,
            "ref_images": refs,
            "previz_manifest": previz_rel,
            "previz_shot": previz_shot,
            "reasons": reasons,
        },
    }


def create_draft_project(body: dict[str, Any], created_by: str = "agent") -> dict[str, Any]:
    idea = str(body.get("idea") or "").strip()
    prompt_override = str(body.get("prompt") or "").strip()
    if not idea and not prompt_override:
        raise ValueError("至少写一个想法，或直接给一份提示词")

    title = str(body.get("title") or "").strip()[:120] or "未命名项目"
    description = str(body.get("description") or "").strip()[:2000]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = PROJECTS_ROOT / f"draft_{stamp}"
    suffix = 2
    while target.exists():
        target = PROJECTS_ROOT / f"draft_{stamp}_{suffix}"
        suffix += 1
    target.mkdir(parents=True)
    (target / "refs").mkdir()

    refs: list[str] = []
    for raw in body.get("reference_paths") or []:
        source = Path(str(raw)).expanduser().resolve()
        if not source.is_file():
            raise ValueError(f"reference not found: {source}")
        if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError(f"unsupported reference type: {source.suffix}")
        destination = target / "refs" / source.name
        if destination.exists():
            destination = target / "refs" / f"{source.stem}_{uuid.uuid4().hex[:6]}{source.suffix}"
        shutil.copy2(source, destination)
        refs.append(f"refs/{destination.name}")

    previz_rel = None
    previz_source = str(body.get("previz_manifest") or "").strip()
    if previz_source:
        source = Path(previz_source).expanduser().resolve()
        _validate_asset_file(source, "previz_manifest")
        previz_dir = target / "previz"
        previz_dir.mkdir(exist_ok=True)
        destination = previz_dir / _safe_filename(source.name, "previz_manifest.json")
        if destination.suffix.lower() != ".json":
            destination = destination.with_suffix(".json")
        shutil.copy2(source, destination)
        previz_rel = f"previz/{destination.name}"

    now = _now()
    (target / "project.json").write_text(
        json.dumps({
            "title": title,
            "description": description,
            "status": "draft",
            "created_by": created_by,
            "created_at": now,
            "updated_at": now,
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    compile_body = dict(body)
    compile_body["idea"] = idea or prompt_override
    compile_body["prompt"] = prompt_override
    compile_body["ref_images"] = refs
    if previz_rel:
        compile_body["previz_manifest"] = previz_rel
    result = _agent_compile(
        target,
        compile_body,
        show_name="show.json",
        prompt_name="s01.txt",
        shot_id="s01",
    )
    return {"project": project_detail(str(target)), **result}


def update_shot(project_value: str, show_value: str, shot_id: str, body: dict[str, Any]) -> dict[str, Any]:
    project = _project_dir(project_value)
    show_path = _file_under(show_value, project, (".json",))
    data = _read_json(show_path)
    shots = data.get("shots") if isinstance(data.get("shots"), list) else []
    shot = next((item for item in shots if isinstance(item, dict) and str(item.get("id")) == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in {show_path.name}")

    if "mode" in body:
        mode = str(body.get("mode") or "").strip().lower()
        if mode not in {"t2v", "ref2va"}:
            raise ValueError("mode must be t2v or ref2va")
        shot["mode"] = mode
    if "template" in body:
        template = str(body.get("template") or "").strip()
        if not template:
            raise ValueError("template cannot be empty")
        shot["template"] = template
    if "length" in body:
        length = int(body.get("length"))
        if length <= 0 or length > 1000:
            raise ValueError("length must be between 1 and 1000")
        shot["length"] = length
    if "seed" in body:
        shot["seed"] = int(body.get("seed"))
    if "steps" in body:
        value = body.get("steps")
        if value in (None, ""):
            shot.pop("steps", None)
        else:
            steps = int(value)
            if steps < 1 or steps > 200:
                raise ValueError("steps must be between 1 and 200")
            shot["steps"] = steps
    if "resolution" in body:
        resolution = str(body.get("resolution") or "").strip()
        if not re.fullmatch(r"\d{2,5}x\d{2,5}", resolution):
            raise ValueError("resolution must look like 1344x768")
        shot["resolution"] = resolution
    if "profile" in body:
        profile = str(body.get("profile") or "").strip()
        if profile:
            shot["profile"] = profile
        else:
            shot.pop("profile", None)
    if "ref_images" in body:
        refs: list[str] = []
        for value in body.get("ref_images") or []:
            path = _file_under(str(project / str(value)), project, (".png", ".jpg", ".jpeg", ".webp"))
            refs.append(str(path.relative_to(project)).replace("\\", "/"))
        shot["ref_images"] = refs
    if "white_model" in body:
        white = body.get("white_model")
        if not white:
            shot.pop("white_model", None)
        elif isinstance(white, dict):
            proxy = str(white.get("proxy") or "").strip()
            if not proxy:
                raise ValueError("white_model.proxy is required")
            path = _file_under(str(project / proxy), project, (".mp4", ".mov", ".webm"))
            shot["white_model"] = {
                "proxy": str(path.relative_to(project)).replace("\\", "/"),
                "version": str(white.get("version") or "reference_video"),
            }
        else:
            raise ValueError("white_model must be an object or null")
    if "previz_manifest" in body:
        value = str(body.get("previz_manifest") or "").strip()
        if value:
            path = _file_under(str(project / value), project, (".json",))
            data["previz_manifest"] = str(path.relative_to(project)).replace("\\", "/")
            if "previz_shot" not in body:
                try:
                    manifest = _read_json(path)
                    manifest_shots = manifest.get("shots") if isinstance(manifest.get("shots"), list) else []
                    first = manifest_shots[0] if manifest_shots and isinstance(manifest_shots[0], dict) else {}
                    shot["previz_shot"] = str(first.get("shot_id") or shot_id)
                except (OSError, ValueError, json.JSONDecodeError):
                    shot["previz_shot"] = shot_id
        else:
            data.pop("previz_manifest", None)
            shot.pop("previz_shot", None)
    if "previz_shot" in body:
        value = str(body.get("previz_shot") or "").strip()
        if value:
            shot["previz_shot"] = value
        else:
            shot.pop("previz_shot", None)

    show_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return show_detail(str(show_path))


class AssistantError(ValueError):
    pass


def _assistant_config() -> dict[str, Any]:
    data = dict(ASSISTANT_DEFAULTS)
    if ASSISTANT_CONFIG_FILE.is_file():
        try:
            raw = json.loads(ASSISTANT_CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in ("base_url", "api_key", "model", "temperature", "max_tokens"):
                    if key in raw:
                        data[key] = raw[key]
        except (OSError, json.JSONDecodeError):
            pass
    overrides = {
        "base_url": os.environ.get("H3_ASSISTANT_BASE_URL"),
        "api_key": os.environ.get("H3_ASSISTANT_API_KEY"),
        "model": os.environ.get("H3_ASSISTANT_MODEL"),
    }
    for key, value in overrides.items():
        if value:
            data[key] = value
    data["base_url"] = str(data.get("base_url") or "").strip()
    data["api_key"] = str(data.get("api_key") or "").strip()
    data["model"] = str(data.get("model") or "").strip()
    try:
        data["temperature"] = min(2.0, max(0.0, float(data.get("temperature") or 0.4)))
    except (TypeError, ValueError):
        data["temperature"] = 0.4
    try:
        data["max_tokens"] = min(32768, max(256, int(data.get("max_tokens") or 4096)))
    except (TypeError, ValueError):
        data["max_tokens"] = 4096
    return data


def _assistant_public_config(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or _assistant_config()
    key = str(cfg.get("api_key") or "")
    if len(key) > 10:
        masked = f"{key[:4]}…{key[-4:]}"
    elif key:
        masked = "•" * len(key)
    else:
        masked = ""
    return {
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "temperature": cfg["temperature"],
        "max_tokens": cfg["max_tokens"],
        "api_key_set": bool(key),
        "api_key_masked": masked,
        "configured": bool(cfg["base_url"] and cfg["model"] and key),
    }


def _assistant_save_config(body: dict[str, Any]) -> dict[str, Any]:
    with ASSISTANT_LOCK:
        cfg = _assistant_config()
        if "base_url" in body:
            base_url = str(body.get("base_url") or "").strip().rstrip("/")
            if base_url and not re.match(r"^https?://", base_url, re.I):
                raise AssistantError("Base URL 必须以 http:// 或 https:// 开头")
            cfg["base_url"] = base_url
        if "model" in body:
            cfg["model"] = str(body.get("model") or "").strip()[:200]
        if "temperature" in body:
            try:
                cfg["temperature"] = min(2.0, max(0.0, float(body.get("temperature"))))
            except (TypeError, ValueError):
                raise AssistantError("temperature 必须是数字")
        if "max_tokens" in body:
            try:
                cfg["max_tokens"] = min(32768, max(256, int(body.get("max_tokens"))))
            except (TypeError, ValueError):
                raise AssistantError("max_tokens 必须是整数")
        if "api_key" in body:
            api_key = str(body.get("api_key") or "").strip()
            if api_key:
                cfg["api_key"] = api_key
        if body.get("clear_key") is True:
            cfg["api_key"] = ""
        ASSISTANT_CONFIG_FILE.write_text(
            json.dumps({
                "base_url": cfg["base_url"],
                "api_key": cfg["api_key"],
                "model": cfg["model"],
                "temperature": cfg["temperature"],
                "max_tokens": cfg["max_tokens"],
            }, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return _assistant_public_config(cfg)


def _assistant_endpoint(base_url: str) -> str:
    url = base_url.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if re.search(r"/v\d+$", url):
        return url + "/chat/completions"
    return url + "/v1/chat/completions"


def _assistant_error_detail(raw: bytes) -> str:
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except (ValueError, json.JSONDecodeError):
        return raw.decode("utf-8", errors="replace")[:400]
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("type") or error)[:400]
        if error:
            return str(error)[:400]
        if data.get("message"):
            return str(data["message"])[:400]
    return json.dumps(data, ensure_ascii=False)[:400]


def _assistant_llm(
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    max_tokens: int | None = None,
    timeout: float = 180.0,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = cfg or _assistant_config()
    if not cfg["base_url"] or not cfg["model"] or not cfg["api_key"]:
        raise AssistantError("请先在「AI 助理 → 模型设置」里填写 Base URL、API Key 和 Model")
    payload: dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": cfg["temperature"],
        "max_tokens": int(max_tokens or cfg["max_tokens"]),
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    request = Request(
        _assistant_endpoint(cfg["base_url"]),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise AssistantError(f"模型接口返回 {exc.code}：{_assistant_error_detail(exc.read())}") from exc
    except (TimeoutError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        raise AssistantError(f"连接模型接口失败：{reason}") from exc
    if not isinstance(data, dict):
        raise AssistantError("模型接口返回了非 JSON 对象")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise AssistantError(f"模型接口没有返回 choices：{json.dumps(data, ensure_ascii=False)[:300]}")
    return data


def _assistant_tools() -> list[dict[str, Any]]:
    project = {"type": "string", "description": "项目文件夹名（如 demo_project）或绝对路径"}
    shot = {"type": "string", "description": "镜头 id，例如 s01"}
    prompt = {"type": "string", "description": "相对项目的提示词路径，例如 prompts/s01.txt；留空表示第一镜"}
    quality = {"type": "string", "enum": ["fast", "standard", "high"], "description": "fast=640x352，standard/high=1344x768"}
    duration = {"type": "integer", "enum": [5, 10, 15], "description": "时长秒数"}
    aspect = {"type": "string", "enum": ["16:9", "9:16"], "description": "画幅"}

    def schema(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required or [],
                },
            },
        }

    return [
        schema("list_projects", "列出工作台里的项目和草稿，先看有没有同类项目。", {}),
        schema("get_project", "读取一个项目的元数据和默认 show 的镜头参数；改项目前先调用。", {"project": project}, ["project"]),
        schema(
            "create_draft",
            "从一句创作 brief 新建项目草稿，并生成 show.json、prompts/s01.txt；不会提交生成。",
            {
                "title": {"type": "string", "description": "中文项目名"},
                "description": {"type": "string", "description": "中文项目简介"},
                "idea": {"type": "string", "description": "创作 brief：主体、场景、动作、光线、时长"},
                "duration_s": duration,
                "aspect": aspect,
                "quality": quality,
                "reference_paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选：本机绝对图片路径，会复制进项目 refs/",
                },
                "previz_manifest": {
                    "type": "string",
                    "description": "可选：本机绝对 JSON manifest 路径，会复制进项目 previz/",
                },
            },
            ["title", "description", "idea"],
        ),
        schema(
            "import_asset",
            "把本机文件复制进项目：kind=ref|previz|previz_manifest；返回项目内相对路径。",
            {
                "project": project,
                "source": {"type": "string", "description": "本机绝对文件路径"},
                "kind": {"type": "string", "enum": ["ref", "previz", "previz_manifest"]},
            },
            ["project", "source", "kind"],
        ),
        schema(
            "update_project",
            "修改项目的中文标题和简介；省略的字段保持不变。",
            {"project": project, "title": {"type": "string"}, "description": {"type": "string"}},
            ["project"],
        ),
        schema("read_prompt", "读取六字段提示词全文；prompt 留空表示第一镜。", {"project": project, "prompt": prompt}, ["project"]),
        schema(
            "write_prompt",
            "写入六字段提示词全文。写完必须再 read_prompt 回读确认。",
            {"project": project, "prompt": prompt, "text": {"type": "string", "description": "完整提示词文本"}},
            ["project", "text"],
        ),
        schema(
            "update_shot",
            "修改镜头生成参数：路线/模板/帧数/seed/分辨率/profile/参考图/白模；不会提交。",
            {
                "project": project,
                "shot_id": shot,
                "mode": {"type": "string", "enum": ["t2v", "ref2va"]},
                "template": {"type": "string", "enum": ["h3_c_t2va768", "h3_c_ref2va768"]},
                "length": {"type": "integer", "enum": [124, 244, 362], "description": "5/10/15 秒"},
                "seed": {"type": "integer"},
                "resolution": {"type": "string", "enum": ["640x352", "352x640", "1344x768", "768x1344"]},
                "profile": {"type": "string", "enum": ["fast", "balanced", "quality", ""], "description": "空字符串表示清除"},
                "steps": {"type": "integer", "minimum": 1, "maximum": 200, "description": "自定义采样步数；优先于 profile，传 null 清除"},
                "ref_images": {"type": "array", "items": {"type": "string"}, "description": "项目内参考图路径"},
                "clear_white_model": {"type": "boolean"},
                "previz_manifest": {"type": "string", "description": "项目内 previz JSON manifest 路径；空字符串清除"},
                "previz_shot": {"type": "string", "description": "manifest 里的镜头 id"},
                "clear_previz": {"type": "boolean"},
            },
            ["project", "shot_id"],
        ),
        schema("list_jobs", "列出最近任务，可按项目过滤；只读。", {"project": project, "limit": {"type": "integer"}}),
        schema("job_status", "读取单个任务的进度、错误和产出；只读。", {"job_id": {"type": "string"}}, ["job_id"]),
        schema("list_assets", "列出项目资产及其 used_by 血缘；只读。", {"project": project}, ["project"]),
    ]


def _compact_project(meta: dict[str, Any]) -> dict[str, Any]:
    keys = ("name", "title", "description", "status", "created_by", "path", "default_show", "shots_count", "modes")
    return {key: meta.get(key) for key in keys}


def _compact_shot(shot: dict[str, Any]) -> dict[str, Any]:
    keys = ("id", "prompt", "mode", "template", "length", "seed", "fps", "resolution", "profile", "steps",
            "ref_images", "white_model", "previz_shot", "status", "output")
    return {key: shot.get(key) for key in keys}


def _compact_show(show: dict[str, Any]) -> dict[str, Any]:
    return {
        "path": show.get("path"),
        "project": show.get("project"),
        "previz_manifest": show.get("previz_manifest"),
        "shots": [_compact_shot(shot) for shot in show.get("shots") or [] if isinstance(shot, dict)],
    }


def _compact_job(job: dict[str, Any], *, logs: int = 0) -> dict[str, Any]:
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    outputs = []
    for item in job.get("outputs") or []:
        if isinstance(item, dict):
            outputs.append({
                "path": item.get("path"),
                "exists": item.get("exists"),
                "verified": item.get("verified"),
                "width": item.get("video_width"),
                "height": item.get("video_height"),
                "duration_s": item.get("duration_seconds"),
            })
    result = {
        "id": job.get("id"),
        "name": job.get("name") or "",
        "state": job.get("state"),
        "created_at": job.get("created_at"),
        "elapsed_seconds": job.get("elapsed_seconds"),
        "project": meta.get("project"),
        "shot_id": meta.get("shot_id"),
        "progress": job.get("progress"),
        "error": job.get("error"),
        "outputs": outputs,
    }
    if logs:
        result["log"] = (job.get("log") or [])[-logs:]
    return result


def _assistant_prompt_path(project_value: str, prompt: str) -> tuple[Path, str]:
    project = _project_dir(project_value)
    if prompt.strip():
        return _file_under(str(project / prompt.strip()), project, (".txt", ".md")), str(project)
    detail = project_detail(str(project))
    show_path = project / str(detail["default_show"])
    show = show_detail(str(show_path))
    first = next((shot for shot in show.get("shots") or [] if shot.get("prompt")), None)
    if not first:
        raise AssistantError("项目没有提示词文件")
    return _file_under(str(project / str(first["prompt"])), project, (".txt", ".md")), str(project)


def _assistant_get_project(project_value: str) -> dict[str, Any]:
    detail = project_detail(project_value)
    show = None
    if detail.get("default_show"):
        show = show_detail(str(Path(detail["path"]) / str(detail["default_show"])))
    return {
        "project": _compact_project(detail),
        "show": _compact_show(show) if show else None,
    }


def _assistant_run_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "list_projects":
        return [_compact_project(project) for project in list_projects()]
    if name == "get_project":
        return _assistant_get_project(str(args.get("project") or ""))
    if name == "create_draft":
        result = create_draft_project({
            "title": str(args.get("title") or ""),
            "description": str(args.get("description") or ""),
            "idea": str(args.get("idea") or ""),
            "duration_s": args.get("duration_s") or 5,
            "aspect": args.get("aspect") or "16:9",
            "quality": args.get("quality") or "standard",
            "reference_paths": args.get("reference_paths") or [],
            "previz_manifest": str(args.get("previz_manifest") or ""),
        }, created_by="assistant")
        show = result.get("show") or {}
        return {
            "project": _compact_project(result.get("project") or {}),
            "show": _compact_show(show),
            "decision": result.get("decision"),
        }
    if name == "import_asset":
        detail = project_detail(str(args.get("project") or ""))
        return import_asset(
            detail["path"],
            str(args.get("source") or ""),
            str(args.get("kind") or "ref"),
        )
    if name == "update_project":
        detail = project_detail(str(args.get("project") or ""))
        updated = update_project_meta(detail["path"], {
            "title": args.get("title") if args.get("title") is not None else detail.get("title"),
            "description": args.get("description") if args.get("description") is not None else detail.get("description"),
        })
        return {"project": _compact_project(updated)}
    if name == "read_prompt":
        path, _ = _assistant_prompt_path(str(args.get("project") or ""), str(args.get("prompt") or ""))
        return {"path": str(path), "text": path.read_text(encoding="utf-8")}
    if name == "write_prompt":
        path, _ = _assistant_prompt_path(str(args.get("project") or ""), str(args.get("prompt") or ""))
        text = str(args.get("text") or "")
        path.write_text(text, encoding="utf-8")
        return {"path": str(path), "bytes": len(text.encode("utf-8"))}
    if name == "update_shot":
        detail = project_detail(str(args.get("project") or ""))
        shot_id = str(args.get("shot_id") or "")
        show_path = str((Path(detail["path"]) / str(detail["default_show"])).resolve())
        body: dict[str, Any] = {"project": detail["path"], "show": show_path, "shot_id": shot_id}
        for key in ("mode", "template", "length", "seed", "resolution", "profile", "steps", "ref_images",
                    "previz_manifest", "previz_shot"):
            if key in args and args[key] is not None:
                body[key] = args[key]
        if args.get("clear_white_model") is True:
            body["white_model"] = None
        if args.get("clear_previz") is True:
            body["previz_manifest"] = None
            body["previz_shot"] = None
        updated = update_shot(detail["path"], show_path, shot_id, body)
        shot = next((item for item in updated.get("shots") or [] if str(item.get("id")) == shot_id), {})
        return {"project": _compact_project(detail), "show": show_path, "shot": _compact_shot(shot)}
    if name == "list_jobs":
        with JOBS_LOCK:
            jobs = sorted(JOBS.values(), key=lambda item: item.get("created_at", ""), reverse=True)
        project_value = str(args.get("project") or "")
        if project_value:
            detail = project_detail(project_value)
            jobs = [job for job in jobs if (job.get("meta") or {}).get("project") == detail["path"]]
        try:
            limit = min(20, max(1, int(args.get("limit") or 6)))
        except (TypeError, ValueError):
            limit = 6
        return [_compact_job(job) for job in jobs[:limit]]
    if name == "job_status":
        job_id = str(args.get("job_id") or "")
        job = JOBS.get(job_id)
        if job is None:
            raise AssistantError(f"job not found: {job_id}")
        return _compact_job(job, logs=8)
    if name == "list_assets":
        view = project_assets(str(args.get("project") or ""))
        assets = []
        for asset in (view.get("assets") or [])[:40]:
            assets.append({
                "id": asset.get("id"),
                "kind": asset.get("kind"),
                "name": asset.get("name"),
                "path": asset.get("path"),
                "used_by": asset.get("used_by"),
                "related_ids": asset.get("related_ids"),
            })
        return {"project": view.get("project"), "assets": assets}
    raise AssistantError(f"unknown tool: {name}")


def _assistant_trace_args(args: dict[str, Any]) -> dict[str, Any]:
    traced: dict[str, Any] = {}
    for key, value in args.items():
        if key == "text" and isinstance(value, str):
            traced[key] = f"<{len(value)} chars>"
        elif isinstance(value, str) and len(value) > 240:
            traced[key] = value[:240] + "…"
        else:
            traced[key] = value
    return traced


def _assistant_system_prompt(context: dict[str, Any] | None) -> str:
    current = "当前没有打开项目。"
    if context:
        current = f"用户当前打开的项目：\n{json.dumps(context, ensure_ascii=False, indent=2)}"
    return f"""你是 H3Lite Studio 工作台内置的视频创作助理。你能通过工具查看和修改本地项目，但**不能提交生成**；提交必须由用户在工作台点「一键提交」。

工作方式：
- 用户描述想拍的内容时，先判断是新建还是修改当前项目。
- 新建：调用 create_draft；有本机素材时传 reference_paths / previz_manifest，或先 import_asset 复制进项目；然后 read_prompt 读骨架，按六字段写一版完整、可执行的提示词，用 write_prompt 写回；必要时用 update_shot 调整 seed、路线、参考图/previz。
- 修改：先 get_project / read_prompt，不要猜 shot id。
- 每次工具调用后用中文说明改了什么、项目名和路径；最后提醒用户检查提示词并点提交。
- 不要连续创建重复项目；先 list_projects 看有没有同类。
- 不要生成色情、裸露或露骨性内容；遇到这类请求直接拒绝，可给非露骨替代方案。
- 提示词六字段：subject_definitions、summary、retention_analysis、integrated_multimodal_description、overall_soundscape、non_diegetic_music。
- 5 秒=124 帧，10 秒=244，15 秒=362；fast=640×352，standard/high=1344×768；Ref2VA 需要参考图或白模，否则用 T2V。
- 提示词用英文写；与用户对话用中文。

{current}
"""


def _assistant_chat(body: dict[str, Any]) -> dict[str, Any]:
    message = str(body.get("message") or "").strip()
    if not message:
        raise AssistantError("先写一句你想让助理做什么")
    cfg = _assistant_config()
    if not cfg["base_url"] or not cfg["model"] or not cfg["api_key"]:
        raise AssistantError("请先在「AI 助理 → 模型设置」里填写 Base URL、API Key 和 Model")

    history: list[dict[str, str]] = []
    for item in (body.get("history") or [])[-12:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
            history.append({"role": role, "content": content[:6000]})

    context = None
    project_value = str(body.get("project") or "").strip()
    if project_value:
        try:
            context = _assistant_get_project(project_value)
            shot_id = str(body.get("shot_id") or "").strip()
            if shot_id:
                context["selected_shot"] = shot_id
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            context = {"error": f"读取当前项目失败：{exc}"}

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _assistant_system_prompt(context)},
        *history,
        {"role": "user", "content": message},
    ]
    tools = _assistant_tools()
    trace: list[dict[str, Any]] = []
    projects: dict[str, dict[str, Any]] = {}
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    for _round in range(ASSISTANT_MAX_ROUNDS):
        data = _assistant_llm(messages, tools=tools)
        current_usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        for key in usage:
            try:
                usage[key] += int(current_usage.get(key) or 0)
            except (TypeError, ValueError):
                pass
        choice = (data.get("choices") or [{}])[0] or {}
        reply_message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        tool_calls = reply_message.get("tool_calls") or []
        for call in tool_calls:
            if isinstance(call, dict) and not call.get("id"):
                call["id"] = f"call_{uuid.uuid4().hex[:8]}"
        assistant_message: dict[str, Any] = {
            "role": "assistant",
            "content": reply_message.get("content"),
        }
        if tool_calls:
            assistant_message["tool_calls"] = tool_calls
        messages.append(assistant_message)

        if not tool_calls:
            reply = str(reply_message.get("content") or "").strip()
            return {
                "reply": reply or "模型没有返回文本内容。",
                "tool_trace": trace,
                "projects": list(projects.values()),
                "usage": usage,
            }

        for call in tool_calls:
            if not isinstance(call, dict):
                continue
            function = call.get("function") if isinstance(call.get("function"), dict) else {}
            tool_name = str(function.get("name") or "")
            raw_args = function.get("arguments")
            if isinstance(raw_args, dict):
                tool_args = raw_args
            else:
                try:
                    tool_args = json.loads(str(raw_args or "{}"))
                except (TypeError, ValueError, json.JSONDecodeError):
                    tool_args = {}
                if not isinstance(tool_args, dict):
                    tool_args = {}
            call_id = str(call.get("id") or f"call_{uuid.uuid4().hex[:8]}")
            try:
                result = _assistant_run_tool(tool_name, tool_args)
                ok = True
                if isinstance(result, dict):
                    project_meta = result.get("project")
                    if isinstance(project_meta, dict) and project_meta.get("path"):
                        projects[str(project_meta["path"])] = project_meta
                summary = None
                if isinstance(result, dict):
                    project_meta = result.get("project") if isinstance(result.get("project"), dict) else None
                    if project_meta:
                        summary = project_meta.get("title") or project_meta.get("name") or project_meta.get("path")
                    if not summary:
                        summary = result.get("path") or result.get("show")
                    if isinstance(summary, dict):
                        summary = summary.get("path")
                trace.append({
                    "name": tool_name,
                    "args": _assistant_trace_args(tool_args),
                    "ok": True,
                    "summary": summary if isinstance(summary, str) else None,
                })
            except Exception as exc:  # tool errors go back to the model so it can recover
                result = {"ok": False, "error": str(exc)}
                ok = False
                trace.append({"name": tool_name, "args": _assistant_trace_args(tool_args), "ok": False, "error": str(exc)})
            content = json.dumps(result, ensure_ascii=False)
            if len(content) > ASSISTANT_MAX_TOOL_CHARS:
                content = content[:ASSISTANT_MAX_TOOL_CHARS] + "\n...(truncated)"
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "name": tool_name,
                "content": content,
            })
            if not ok:
                continue

    return {
        "reply": "工具调用轮次过多，已停止。请缩小需求，或直接告诉我项目和镜头 id。",
        "tool_trace": trace,
        "projects": list(projects.values()),
        "usage": usage,
    }


def _assistant_test(body: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = _assistant_config()
    if isinstance(body, dict):
        for key in ("base_url", "model", "api_key"):
            value = str(body.get(key) or "").strip()
            if value:
                cfg[key] = value
        for key in ("temperature", "max_tokens"):
            if body.get(key) not in (None, ""):
                cfg[key] = body[key]
    if not cfg["base_url"] or not cfg["model"] or not cfg["api_key"]:
        raise AssistantError("请先填写 Base URL、API Key 和 Model")
    started = time.time()
    data = _assistant_llm(
        [{"role": "user", "content": "只回复两个字：可用"}],
        max_tokens=64,
        timeout=40,
        cfg=cfg,
    )
    message = ((data.get("choices") or [{}])[0].get("message") or {})
    reply = str(message.get("content") or "").strip()
    return {
        "model": cfg["model"],
        "reply": reply[:200],
        "latency_ms": int((time.time() - started) * 1000),
    }


def agent_integration(base_url: str = "http://127.0.0.1:8765") -> dict[str, Any]:
    mcp_path = ROOT / "h3lite_mcp.py"
    config_path = ROOT / ".zcode" / "config.json"
    config = {
        "mcp": {
            "servers": {
                "h3lite": {
                    "type": "stdio",
                    "command": sys.executable,
                    "args": [str(mcp_path)],
                    "env": {"H3_WORKBENCH_URL": base_url},
                    "timeoutMs": 60000,
                }
            }
        }
    }
    prompt = (
        "你是 H3Lite 的 agent。先读 D:\\H3lite\\workbench\\AGENTS.md，然后调用 "
        "mcp__h3lite__list_projects 了解现有项目。新建内容用 create_draft，改提示词用 "
        "write_prompt，改镜头用 update_shot；只有我明确说“提交/生成”时才调用 "
        "submit_shot 并传 human_confirmed=true。不要生成任何色情、裸露或露骨性内容。"
    )
    return {
        "mode": "mcp",
        "mcp_server": str(mcp_path),
        "config_path": str(config_path),
        "config_written": config_path.is_file(),
        "config": config,
        "command": f'"{sys.executable}" "{mcp_path}"',
        "agents_md": str(ROOT / "AGENTS.md"),
        "prompt": prompt,
        "tools": [
            {"name": "list_projects", "summary": "列项目、草稿/活跃状态、镜头数与路线"},
            {"name": "get_project", "summary": "读项目与默认 show 的全部镜头参数"},
            {"name": "create_draft", "summary": "从一句 brief 建草稿，不提交"},
            {"name": "update_project", "summary": "改中文标题与简介"},
            {"name": "read_prompt", "summary": "读六字段提示词"},
            {"name": "write_prompt", "summary": "写六字段提示词"},
            {"name": "update_shot", "summary": "改路线/模板/帧数/seed/分辨率/profile/参考图/白模"},
            {"name": "compile_shot", "summary": "从 brief 编译新镜头卡"},
            {"name": "submit_shot", "summary": "提交单镜，需 human_confirmed=true"},
            {"name": "list_jobs", "summary": "列最近任务"},
            {"name": "job_status", "summary": "查任务状态与产出"},
            {"name": "list_assets", "summary": "查资产与血缘"},
        ],
    }


def agent_schema() -> dict[str, Any]:
    return {
        "name": "H3Lite Workbench Agent API",
        "version": 2,
        "base_url": "http://127.0.0.1:8765",
        "principle": (
            "Primary integration is MCP (h3lite_mcp.py), like ZCode: an interactive agent gets project, "
            "prompt, shot, submit and job tools. The HTTP draft API below is for unattended clients and "
            "intentionally has no submit endpoint. MCP submit_shot requires human_confirmed=true and an "
            "explicit human request in the current conversation."
        ),
        "mcp": {
            "server": "D:\\H3lite\\workbench\\h3lite_mcp.py",
            "config": ".zcode/config.json",
            "integration": "GET /api/agent/integration",
            "tools": [
                "list_projects", "get_project", "create_draft", "update_project",
                "read_prompt", "write_prompt", "update_shot", "compile_shot",
                "submit_shot", "list_jobs", "job_status", "list_assets",
            ],
        },
        "auth": "Set H3_AGENT_TOKEN and send X-H3-Agent-Token to require a token; local-only by default.",
        "endpoints": {
            "GET /api/agent/projects": "List projects and drafts.",
            "GET /api/agent/project?path=<project>": "Read project, show, shots and run state.",
            "POST /api/agent/project/draft": "Create a draft project from a brief. Human submits later.",
            "POST /api/agent/project/meta": "Edit project title / description.",
            "POST /api/agent/prompt": "Edit a prompt file.",
            "POST /api/agent/shot": "Edit shot mode / template / resolution / frames / seed / refs.",
        },
        "draft_body_example": {
            "title": "雨夜外卖员",
            "description": "一个雨夜外卖员在霓虹巷口停下，抬头看向楼上的灯。",
            "idea": "成年男性外卖员，雨夜，霓虹巷口，停下电动车，抬头看向楼上的一盏暖灯；5 秒，冷蓝雨夜与暖黄窗口对比。",
            "duration_s": 5,
            "aspect": "16:9",
            "quality": "standard",
        },
        "workflow": [
            "MCP: connect h3lite, call list_projects/get_project, then create_draft or update_shot/write_prompt.",
            "MCP: call submit_shot(human_confirmed=true) only when the human explicitly asks to generate.",
            "HTTP: POST /api/agent/project/draft; the human opens the project, edits and submits in the Workbench.",
        ],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "H3LiteWorkbench/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _error(self, status: int, message: str) -> None:
        self._send_json(status, {"ok": False, "error": message})

    def _read_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _handle_upload(self, parsed) -> None:
        temporary: Path | None = None
        try:
            query = parse_qs(parsed.query)
            project = _project_dir(query.get("project", [""])[0])
            kind = query.get("kind", ["ref"])[0]
            filename = query.get("name", ["upload.bin"])[0]
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                raise ValueError("empty upload")
            if length > MAX_UPLOAD_BYTES:
                self.close_connection = True
                self._error(413, f"文件超过 {MAX_UPLOAD_BYTES // (1024 * 1024)} MB 上限")
                return
            destination, relative = _asset_destination(project, kind, filename)
            temporary = destination.with_name(destination.name + ".part")
            remaining = length
            with temporary.open("wb") as handle:
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ValueError("upload interrupted")
                    handle.write(chunk)
                    remaining -= len(chunk)
            _validate_asset_file(temporary, kind)
            temporary.replace(destination)
            temporary = None
            self._send_json(200, {
                "ok": True,
                "kind": kind,
                "path": relative,
                "name": destination.name,
                "size": destination.stat().st_size,
            })
        except (ValueError, OSError) as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            self.close_connection = True
            self._error(400, str(exc))

    def _send_file(self, path: Path, *, allow_range: bool = False) -> None:
        path = path.resolve()
        if not path.is_file():
            self._error(404, f"file not found: {path}")
            return
        size = path.stat().st_size
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        range_header = self.headers.get("Range") if allow_range else None
        if range_header and range_header.startswith("bytes="):
            try:
                start_text, end_text = range_header[6:].split("-", 1)
                start = int(start_text) if start_text else 0
                end = int(end_text) if end_text else size - 1
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
            except ValueError:
                self._error(416, "invalid range")
                return
            with path.open("rb") as handle:
                handle.seek(start)
                chunk = handle.read(end - start + 1)
            self.send_response(206)
            self.send_header("Content-Type", content_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(len(chunk)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(chunk)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with path.open("rb") as handle:
            shutil.copyfileobj(handle, self.wfile)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path.startswith("/api/agent/") and AGENT_TOKEN:
                if self.headers.get("X-H3-Agent-Token") != AGENT_TOKEN:
                    self._error(401, "invalid agent token")
                    return
            if parsed.path == "/":
                self._send_file(ROOT / "static" / "index.html")
                return
            if parsed.path.startswith("/static/"):
                relative = unquote(parsed.path[len("/static/"):])
                target = (ROOT / "static" / relative).resolve()
                if ROOT / "static" not in target.parents:
                    self._error(403, "forbidden")
                    return
                self._send_file(target)
                return
            if parsed.path == "/api/projects":
                self._send_json(200, {"ok": True, "projects": list_projects()})
                return
            if parsed.path == "/api/jobs":
                with JOBS_LOCK:
                    jobs = sorted(JOBS.values(), key=lambda item: item.get("created_at", ""), reverse=True)
                self._send_json(200, {"ok": True, "jobs": jobs})
                return
            if parsed.path == "/api/queue":
                active = _active_jobs()
                comfy = _comfy_queue_ids()
                self._send_json(200, {
                    "ok": True,
                    "active": active,
                    "comfyui": {
                        "reachable": comfy is not None,
                        "running": sorted(comfy[0]) if comfy else [],
                        "pending": sorted(comfy[1]) if comfy else [],
                    },
                    "guard": QUEUE_GUARD,
                })
                return
            if parsed.path == "/api/takes":
                self._send_json(200, {
                    "ok": True,
                    "takes": takes_for_project(parse_qs(parsed.query).get("project", [""])[0]),
                })
                return
            if parsed.path == "/api/agent/schema":
                self._send_json(200, {"ok": True, "schema": agent_schema()})
                return
            if parsed.path == "/api/agent/integration":
                base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
                self._send_json(200, {"ok": True, "integration": agent_integration(base_url)})
                return
            if parsed.path == "/api/assistant/config":
                self._send_json(200, {"ok": True, "config": _assistant_public_config()})
                return
            if parsed.path == "/AGENTS.md":
                self._send_file(ROOT / "AGENTS.md")
                return
            if parsed.path == "/api/agent/projects":
                self._send_json(200, {"ok": True, "projects": list_projects()})
                return
            query = parse_qs(parsed.query)
            if parsed.path == "/api/agent/project":
                self._send_json(200, {"ok": True, "project": project_detail(query.get("path", [""])[0])})
                return
            if parsed.path == "/api/project":
                self._send_json(200, {"ok": True, "project": project_detail(query.get("path", [""])[0])})
                return
            if parsed.path == "/api/assets":
                self._send_json(200, {"ok": True, "view": project_assets(query.get("path", [""])[0])})
                return
            if parsed.path == "/api/show":
                self._send_json(200, {"ok": True, "show": show_detail(query.get("path", [""])[0])})
                return
            if parsed.path == "/api/prompt":
                path = Path(query.get("path", [""])[0]).expanduser().resolve()
                project = _project_dir(str(path.parent.parent))
                prompt = _file_under(str(path), project, (".txt", ".md"))
                self._send_json(200, {"ok": True, "path": str(prompt), "text": prompt.read_text(encoding="utf-8")})
                return
            if parsed.path == "/api/job":
                job_id = query.get("id", [""])[0]
                job = JOBS.get(job_id)
                if job is None:
                    self._error(404, "job not found")
                    return
                self._send_json(200, {"ok": True, "job": job})
                return
            if parsed.path == "/media":
                value = query.get("path", [""])[0]
                target = Path(value).expanduser().resolve()
                allowed = (OUTPUT_DIR, PROJECTS_ROOT, PREVIEW_DIR)
                if not any(target == root or root in target.parents for root in allowed):
                    self._error(403, "media path outside allowed roots")
                    return
                self._send_file(target, allow_range=True)
                return
            self._error(404, "unknown endpoint")
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            self._error(400, str(exc))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path.startswith("/api/agent/") and AGENT_TOKEN:
                if self.headers.get("X-H3-Agent-Token") != AGENT_TOKEN:
                    self._error(401, "invalid agent token")
                    return
            if parsed.path == "/api/upload":
                self._handle_upload(parsed)
                return
            body = self._read_body()
            if parsed.path == "/api/asset/import":
                self._send_json(200, import_asset(
                    str(body.get("project") or ""),
                    str(body.get("source") or ""),
                    str(body.get("kind") or "ref"),
                ))
                return
            if parsed.path in {"/api/project/draft", "/api/agent/project/draft"}:
                created_by = "agent" if parsed.path.startswith("/api/agent/") else "human"
                self._send_json(200, {"ok": True, **create_draft_project(body, created_by)})
                return
            if parsed.path in {"/api/shot/update", "/api/agent/shot"}:
                show = update_shot(
                    str(body.get("project") or ""),
                    str(body.get("show") or ""),
                    str(body.get("shot_id") or ""),
                    body,
                )
                self._send_json(200, {"ok": True, "show": show})
                return
            if parsed.path == "/api/agent/project/meta":
                self._send_json(200, {
                    "ok": True,
                    "project": update_project_meta(str(body.get("project") or ""), body),
                })
                return
            if parsed.path == "/api/agent/prompt":
                path = Path(str(body.get("path") or "")).expanduser().resolve()
                project = _project_dir(str(path.parent.parent))
                prompt = _file_under(str(path), project, (".txt", ".md"))
                text = str(body.get("text") or "")
                prompt.write_text(text, encoding="utf-8")
                self._send_json(200, {"ok": True, "path": str(prompt), "bytes": len(text.encode("utf-8"))})
                return
            if parsed.path == "/api/assistant/config":
                self._send_json(200, {"ok": True, "config": _assistant_save_config(body)})
                return
            if parsed.path == "/api/assistant/test":
                self._send_json(200, {"ok": True, **_assistant_test(body)})
                return
            if parsed.path == "/api/assistant/chat":
                self._send_json(200, {"ok": True, **_assistant_chat(body)})
                return
            if parsed.path == "/api/prompt":
                path = Path(str(body.get("path") or "")).expanduser().resolve()
                project = _project_dir(str(path.parent.parent))
                prompt = _file_under(str(path), project, (".txt", ".md"))
                text = str(body.get("text") or "")
                prompt.write_text(text, encoding="utf-8")
                self._send_json(200, {"ok": True, "path": str(prompt), "bytes": len(text.encode("utf-8"))})
                return
            if parsed.path == "/api/project/meta":
                self._send_json(200, {
                    "ok": True,
                    "project": update_project_meta(str(body.get("project") or ""), body),
                })
                return
            if parsed.path == "/api/project/create":
                name = str(body.get("name") or "").strip()
                template = str(body.get("template") or "_workbench_smoke")
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", name):
                    raise ValueError("项目名只能用字母、数字、点、下划线、短横线（1-64 位）")
                target = PROJECTS_ROOT / name
                if target.exists():
                    raise ValueError(f"项目已存在：{target}")
                source = _project_dir(template)
                shutil.copytree(
                    source,
                    target,
                    ignore=shutil.ignore_patterns("runs*", "delivery", "qa", "previews", "show_manifest.json", "project.json", "*.log"),
                )
                for show_name in ("show.json", "show_t2v.json", "show_t2v_zh.json"):
                    show_path = target / show_name
                    if not show_path.is_file():
                        continue
                    payload = _read_json(show_path)
                    payload["project"] = name
                    show_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                    break
                self._send_json(200, {"ok": True, "project": project_detail(str(target))})
                return
            if parsed.path == "/api/agent/compile":
                project = _project_dir(str(body.get("project") or ""))
                show_name = Path(str(body.get("show_name") or "show_agent.json")).name
                if not show_name.endswith(".json"):
                    show_name += ".json"
                prompt_name = Path(str(body.get("prompt_name") or "agent01.txt")).name
                if not prompt_name.endswith((".txt", ".md")):
                    prompt_name += ".txt"
                shot_id = re.sub(r"[^A-Za-z0-9._-]+", "_", str(body.get("shot_id") or "agent01")).strip("._-") or "agent01"
                result = _agent_compile(
                    project,
                    body,
                    show_name=show_name,
                    prompt_name=prompt_name,
                    shot_id=shot_id,
                )
                self._send_json(200, {"ok": True, **result})
                return
            if parsed.path == "/api/job/name":
                job_id = str(body.get("id") or "")
                name = str(body.get("name") or "").strip()[:80]
                with JOBS_LOCK:
                    job = JOBS.get(job_id)
                    if job is None:
                        raise ValueError(f"job not found: {job_id}")
                    job["name"] = name
                    job["updated_at"] = _now()
                _save_jobs()
                self._send_json(200, {"ok": True, "job": job})
                return
            if parsed.path == "/api/job/cancel":
                job_id = str(body.get("id") or "")
                result = _cancel_job(job_id)
                self._send_json(200, {"ok": True, **result})
                return
            if parsed.path == "/api/take/accept":
                result = accept_take(
                    str(body.get("project") or ""),
                    str(body.get("shot_id") or ""),
                    str(body.get("take_id") or ""),
                    bool(body.get("accepted", True)),
                )
                self._send_json(200, {"ok": True, **result})
                return
            if parsed.path == "/api/take/delete":
                result = delete_take(
                    str(body.get("project") or ""),
                    str(body.get("shot_id") or ""),
                    str(body.get("take_id") or ""),
                    delete_file=bool(body.get("delete_file", False)),
                )
                self._send_json(200, {"ok": True, **result})
                return
            if parsed.path == "/api/take/rerun":
                seed = body.get("seed")
                job = rerun_take(
                    str(body.get("project") or ""),
                    str(body.get("shot_id") or ""),
                    str(body.get("take_id") or ""),
                    int(seed) if seed not in (None, "") else None,
                )
                self._send_json(200, {"ok": True, "job": job, "take_id": str(body.get("take_id") or "")})
                return
            if parsed.path == "/api/shot/chain":
                result = chain_shot(
                    str(body.get("project") or ""),
                    str(body.get("show") or ""),
                    str(body.get("shot_id") or ""),
                    take_id=str(body.get("take_id") or "") or None,
                    idea=str(body.get("idea") or "") or None,
                )
                self._send_json(200, {"ok": True, **result})
                return
            if parsed.path == "/api/job/retry":
                job_id = str(body.get("id") or "")
                profile_override = str(body.get("profile") or "fast").strip().lower() or None
                job = _retry_job(job_id, profile_override=profile_override)
                self._send_json(200, {"ok": True, "job": job, "retry_of": job_id})
                return
            if parsed.path == "/api/run":
                project = _project_dir(str(body.get("project") or ""))
                show_path = _file_under(str(body.get("show") or ""), project, (".json",))
                shot_id = str(body.get("shot_id") or "")
                prompt_override = str(body.get("prompt") or "").strip() or None
                job = _start_job(project, show_path, shot_id, prompt_override)
                self._send_json(200, {"ok": True, "job": job, "project_status": "active"})
                return
            self._error(404, "unknown endpoint")
        except QueueBusy as exc:
            self._error(409, str(exc))
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            self._error(400, str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=int(os.environ.get("H3_WORKBENCH_PORT", "8765")))
    parser.add_argument("--open", action="store_true", help="open the workbench in the default browser")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"H3Lite Workbench: {url}")
    print(f"projects: {PROJECTS_ROOT}")
    print(f"comfyui:  {COMFYUI}")
    print(f"jobs:     {JOBS_FILE}")
    threading.Thread(target=_reconcile_jobs, daemon=True).start()
    threading.Thread(target=_sync_all_takes, daemon=True).start()
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
