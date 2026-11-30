#!/usr/bin/env python3
"""H3Lite MCP server: let ZCode-like agents operate the workbench with tools.

The workbench owns the project files, the queue and the UI. This process is a
thin stdio MCP bridge over the local HTTP API, so the agent and the human see
the same state. Start the workbench first:

    python server.py --port 8765 --open
    python h3lite_mcp.py          # usually launched by the MCP client

ZCode workspace config example (.zcode/config.json):

    {
      "mcp": {
        "servers": {
          "h3lite": {
            "type": "stdio",
            "command": "D:\\\\Program Files\\\\Python\\\\python.exe",
            "args": ["D:\\\\H3lite\\\\workbench\\\\h3lite_mcp.py"],
            "env": {"H3_WORKBENCH_URL": "http://127.0.0.1:8765"},
            "timeoutMs": 60000
          }
        }
      }
    }

Environment:
  H3_WORKBENCH_URL   default http://127.0.0.1:8765
  H3_AGENT_TOKEN     optional; sent as X-H3-Agent-Token
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP

BASE_URL = os.environ.get("H3_WORKBENCH_URL", "http://127.0.0.1:8765").rstrip("/")
AGENT_TOKEN = os.environ.get("H3_AGENT_TOKEN", "").strip()

INSTRUCTIONS = """
H3Lite Workbench turns one project folder into shots, prompts, runs and a film
view. You operate it through the h3lite tools; do not hand-edit show.json or
prompts unless a tool cannot express the change.

Standard workflow:
1. list_projects / get_project to see the current state.
2. create_draft when the human describes something new. Drafts are cheap and
   editable; the folder id is the technical id, the title is human-facing.
   Pass reference_paths / previz_manifest for local assets, or use import_asset
   to copy a file into an existing project.
3. Refine with update_project, write_prompt, update_shot and compile_shot.
   Read the prompt back after writing it. Keep the six-field H3 prompt shape.
4. Submit only when the current human turn explicitly asks to generate/run.
   Call submit_shot with human_confirmed=true and a short reason.
5. Poll job_status until state is success/failed/verification_failed. The
   result includes output paths; the human can watch the same job in the UI.
6. Before submitting, queue_status shows active workbench jobs and ComfyUI
   running/pending prompts. The workbench enforces one job at a time; when it
   returns busy, wait or ask the human whether to cancel. cancel_job interrupts
   a run; retry_job resubmits a failed job with a faster profile.

Hard boundaries:
- Never create, submit or help with sexual content, nudity or explicit
  content. Refuse and offer a non-explicit alternative.
- Do not submit drafts on your own initiative, and do not submit a shot just
  because a project exists. The human asks for generation.
- Quality mode is slow; prefer fast for smoke tests and standard/high for
  delivery. Do not silently switch a human's chosen quality.
- 5s=124 frames, 10s=244, 15s=362. Ref2VA needs ref_images or previz;
  otherwise use T2V.

If a tool says the workbench is unreachable, ask the human to start it:
  python D:\\H3lite\\workbench\\server.py --port 8765 --open
""".strip()

mcp = FastMCP("h3lite", instructions=INSTRUCTIONS)


def _request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    url = f"{BASE_URL}{path}"
    if params:
        url += "?" + urlencode(params)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    if AGENT_TOKEN:
        headers["X-H3-Agent-Token"] = AGENT_TOKEN
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            raise RuntimeError(f"workbench returned HTTP {exc.code} for {path}") from exc
        raise RuntimeError(str(payload.get("error") or f"HTTP {exc.code}")) from exc
    except URLError as exc:
        raise RuntimeError(
            f"H3Lite Workbench is not reachable at {BASE_URL}. "
            "Start it with: python D:\\H3lite\\workbench\\server.py --port 8765 --open"
        ) from exc
    if not payload.get("ok"):
        raise RuntimeError(str(payload.get("error") or "workbench request failed"))
    return payload


def _detail(project: str) -> dict[str, Any]:
    return _request("GET", "/api/agent/project", params={"path": project})["project"]


def _show(detail: dict[str, Any]) -> dict[str, Any]:
    default_show = detail.get("default_show")
    if not default_show:
        raise RuntimeError(f"project {detail.get('name')} has no show file")
    show_path = (Path(detail["path"]) / str(default_show)).resolve()
    return _request("GET", "/api/show", params={"path": str(show_path)})["show"]


def _resolve_prompt(detail: dict[str, Any], prompt: str) -> str:
    if prompt.strip():
        path = Path(prompt.strip())
        if not path.is_absolute():
            path = Path(detail["path"]) / path
        return str(path.resolve())
    show = _show(detail)
    first = next((shot for shot in show.get("shots") or [] if shot.get("prompt")), None)
    if not first:
        raise RuntimeError("project has no prompt file")
    return str((Path(detail["path"]) / str(first["prompt"])).resolve())


def _shot_body(show: dict[str, Any], shot_id: str) -> dict[str, Any]:
    shot = next((item for item in show.get("shots") or [] if str(item.get("id")) == shot_id), None)
    if shot is None:
        ids = [str(item.get("id")) for item in show.get("shots") or []]
        raise RuntimeError(f"shot {shot_id!r} not found; available: {', '.join(ids) or 'none'}")
    return shot


def _trim_job(job: dict[str, Any], *, logs: int = 0) -> dict[str, Any]:
    meta = job.get("meta") if isinstance(job.get("meta"), dict) else {}
    outputs = []
    for item in job.get("outputs") or []:
        if not isinstance(item, dict):
            continue
        outputs.append({
            "path": item.get("path"),
            "exists": item.get("exists"),
            "verified": item.get("verified"),
            "width": item.get("video_width"),
            "height": item.get("video_height"),
            "duration_s": item.get("duration_seconds"),
            "fps": item.get("fps"),
        })
    trimmed: dict[str, Any] = {
        "id": job.get("id"),
        "name": job.get("name") or "",
        "state": job.get("state"),
        "created_at": job.get("created_at"),
        "updated_at": job.get("updated_at"),
        "elapsed_seconds": job.get("elapsed_seconds"),
        "project": meta.get("project"),
        "show": meta.get("show"),
        "shot_id": meta.get("shot_id"),
        "progress": job.get("progress"),
        "error": job.get("error"),
        "outputs": outputs,
    }
    if logs:
        trimmed["log"] = (job.get("log") or [])[-logs:]
    return trimmed


@mcp.tool()
def list_projects() -> list[dict[str, Any]]:
    """List H3Lite projects: folder id, title, status (draft/active), shot count, modes, refs/previz."""
    projects = _request("GET", "/api/agent/projects")["projects"]
    keys = ("name", "title", "description", "status", "created_by", "path",
            "default_show", "shots_count", "modes", "refs", "previz_manifests")
    return [{key: project.get(key) for key in keys} for project in projects]


@mcp.tool()
def get_project(project: str) -> dict[str, Any]:
    """Read one project by folder id (e.g. demo_project) or absolute path.

    Returns project metadata plus the default show: every shot with mode,
    template, frames, seed, resolution, profile, prompt path, status, output
    and thumbnail. Use this before editing anything.
    """
    detail = _detail(project)
    return {"project": detail, "show": _show(detail)}


@mcp.tool()
def create_draft(
    title: str,
    description: str,
    idea: str,
    duration_s: int = 5,
    aspect: str = "16:9",
    quality: str = "standard",
    reference_paths: list[str] | None = None,
    previz_manifest: str = "",
) -> dict[str, Any]:
    """Create a new draft project from a one-line brief.

    title/description are human-facing Chinese; idea is the creative brief in
    either Chinese or English. duration_s is 5/10/15, aspect is 16:9 or 9:16,
    quality is fast/standard/high. reference_paths optionally copy local image
    files into refs/; previz_manifest optionally copies a local JSON manifest
    into previz/. The draft gets show.json, project.json and prompts/s01.txt
    and is immediately editable. No generation is submitted.
    """
    payload = _request("POST", "/api/agent/project/draft", body={
        "title": title,
        "description": description,
        "idea": idea,
        "duration_s": duration_s,
        "aspect": aspect,
        "quality": quality,
        "reference_paths": reference_paths or [],
        "previz_manifest": previz_manifest,
    })
    return payload


@mcp.tool()
def import_asset(project: str, source: str, kind: str = "ref") -> dict[str, Any]:
    """Copy a local asset into a project: kind=ref|previz|previz_manifest.

    source is an absolute local path. ref accepts png/jpg/jpeg/webp; previz
    accepts mp4/mov/webm/m4v; previz_manifest accepts JSON. Returns the
    project-relative path; attach it with update_shot.
    """
    detail = _detail(project)
    return _request("POST", "/api/asset/import", body={
        "project": detail["path"],
        "source": source,
        "kind": kind,
    })


@mcp.tool()
def update_project(
    project: str,
    title: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Edit a project's human-facing title and/or description; omitted fields stay unchanged."""
    detail = _detail(project)
    return _request("POST", "/api/agent/project/meta", body={
        "project": detail["path"],
        "title": title if title is not None else detail.get("title"),
        "description": description if description is not None else detail.get("description"),
    })["project"]


@mcp.tool()
def read_prompt(project: str, prompt: str = "") -> dict[str, Any]:
    """Read a prompt file. prompt is project-relative (prompts/s01.txt) or absolute; empty = first shot's prompt."""
    detail = _detail(project)
    path = _resolve_prompt(detail, prompt)
    return _request("GET", "/api/prompt", params={"path": path})


@mcp.tool()
def write_prompt(project: str, prompt: str, text: str) -> dict[str, Any]:
    """Replace a prompt file's text. prompt is project-relative or absolute; empty = first shot's prompt.

    Keep the six-field shape (subject_definitions, summary, retention_analysis,
    integrated_multimodal_description, overall_soundscape, non_diegetic_music).
    Read it back with read_prompt after writing.
    """
    detail = _detail(project)
    path = _resolve_prompt(detail, prompt)
    return _request("POST", "/api/agent/prompt", body={"path": path, "text": text})


@mcp.tool()
def update_shot(
    project: str,
    shot_id: str,
    mode: str | None = None,
    template: str | None = None,
    length: int | None = None,
    seed: int | None = None,
    resolution: str | None = None,
    profile: str | None = None,
    steps: int | None = None,
    clear_steps: bool = False,
    ref_images: list[str] | None = None,
    white_model: dict[str, Any] | None = None,
    clear_white_model: bool = False,
    previz_manifest: str | None = None,
    previz_shot: str | None = None,
    clear_previz: bool = False,
    show: str = "",
) -> dict[str, Any]:
    """Edit one shot's generation settings; omitted fields stay unchanged.

    mode: t2v|ref2va. template: h3_c_t2va768|h3_c_ref2va768. length: 124|244|362
    (5/10/15s at 24fps). resolution: 640x352, 1344x768, 352x640, 768x1344.
    profile: fast|balanced|quality|"" (empty clears). steps: custom sampler
    steps 1-200, overrides profile; clear_steps=true removes the override.
    ref_images are project-relative image paths. white_model accepts
    {"proxy": "previz/x.mp4"} or use clear_white_model=true. previz_manifest
    attaches a project-relative JSON manifest; previz_shot selects its shot;
    clear_previz removes the manifest. show defaults to the project's default show.
    """
    detail = _detail(project)
    show_path = str((Path(detail["path"]) / str(show or detail.get("default_show"))).resolve())
    body: dict[str, Any] = {
        "project": detail["path"],
        "show": show_path,
        "shot_id": shot_id,
    }
    for key, value in (
        ("mode", mode), ("template", template), ("length", length),
        ("seed", seed), ("resolution", resolution), ("profile", profile),
        ("steps", steps),
    ):
        if value is not None:
            body[key] = value
    if clear_steps:
        body["steps"] = None
    if ref_images is not None:
        body["ref_images"] = ref_images
    if clear_white_model:
        body["white_model"] = None
    elif white_model is not None:
        body["white_model"] = white_model
    if clear_previz:
        body["previz_manifest"] = None
        body["previz_shot"] = None
    else:
        if previz_manifest is not None:
            body["previz_manifest"] = previz_manifest
        if previz_shot is not None:
            body["previz_shot"] = previz_shot
    updated = _request("POST", "/api/shot/update", body=body)["show"]
    return {"show": show_path, "shot": _shot_body(updated, shot_id)}


@mcp.tool()
def compile_shot(
    project: str,
    idea: str,
    shot_id: str = "agent01",
    prompt: str = "",
    duration_s: int = 5,
    aspect: str = "16:9",
    quality: str = "standard",
    ref_images: list[str] | None = None,
    previz_manifest: str = "",
    seed: int | None = None,
) -> dict[str, Any]:
    """Compile a new shot card from a brief into show_agent.json + prompts/agent01.txt.

    This is the deterministic recipe compiler: it chooses T2V vs Ref2VA, frames,
    resolution and profile, and writes a six-field prompt skeleton. Use it when
    starting a new shot; otherwise edit an existing shot with update_shot.
    """
    detail = _detail(project)
    body: dict[str, Any] = {
        "project": detail["path"],
        "idea": idea,
        "shot_id": shot_id,
        "prompt": prompt,
        "duration_s": duration_s,
        "aspect": aspect,
        "quality": quality,
        "ref_images": ref_images or [],
        "previz_manifest": previz_manifest,
    }
    if seed is not None:
        body["seed"] = seed
    return _request("POST", "/api/agent/compile", body=body)


@mcp.tool()
def submit_shot(
    project: str,
    shot_id: str,
    human_confirmed: bool = False,
    reason: str = "",
    prompt: str = "",
    show: str = "",
) -> dict[str, Any]:
    """Submit one shot to ComfyUI. Only after the human explicitly asks to generate it.

    Set human_confirmed=true only when the current human turn explicitly asks
    to run/generate/submit. reason is a one-line note for the audit trail.
    prompt optionally overrides the prompt text for this run only. Returns a
    job id; poll job_status until it finishes.
    """
    if not human_confirmed:
        raise RuntimeError(
            "submission not confirmed: ask the human to explicitly request generation, "
            "then call again with human_confirmed=true"
        )
    detail = _detail(project)
    show_path = str((Path(detail["path"]) / str(show or detail.get("default_show"))).resolve())
    body: dict[str, Any] = {
        "project": detail["path"],
        "show": show_path,
        "shot_id": shot_id,
    }
    if prompt.strip():
        body["prompt"] = prompt
    payload = _request("POST", "/api/run", body=body)
    return {
        "job": _trim_job(payload["job"]),
        "project_status": payload.get("project_status"),
        "show": show_path,
        "shot_id": shot_id,
        "reason": reason,
        "next": "poll job_status with the job id; it usually takes 1-6 minutes at 5s",
    }


@mcp.tool()
def list_jobs(project: str = "", limit: int = 10) -> list[dict[str, Any]]:
    """List recent jobs, newest first. project filters by folder id or absolute path."""
    jobs = _request("GET", "/api/jobs")["jobs"]
    if project:
        detail = _detail(project)
        needle = detail["path"]
        jobs = [job for job in jobs if (job.get("meta") or {}).get("project") == needle]
    return [_trim_job(job) for job in jobs[: max(1, min(limit, 50))]]


@mcp.tool()
def job_status(job_id: str) -> dict[str, Any]:
    """Read one job's state, progress, error and verified output paths (last 12 log entries)."""
    return _trim_job(_request("GET", "/api/job", params={"id": job_id})["job"], logs=12)


@mcp.tool()
def queue_status() -> dict[str, Any]:
    """Show active workbench jobs and ComfyUI running/pending prompt ids."""
    data = _request("GET", "/api/queue")
    active = [_trim_job(job) for job in data.get("active") or []]
    return {
        "active": active,
        "comfyui": data.get("comfyui"),
        "guard": data.get("guard"),
    }


@mcp.tool()
def cancel_job(job_id: str) -> dict[str, Any]:
    """Cancel a running/pending job and ask ComfyUI to interrupt it."""
    payload = _request("POST", "/api/job/cancel", body={"id": job_id})
    return {
        "job": _trim_job(payload["job"]),
        "comfyui_cancelled": payload.get("comfyui_cancelled"),
        "warning": payload.get("warning"),
    }


@mcp.tool()
def retry_job(job_id: str, profile: str = "fast") -> dict[str, Any]:
    """Resubmit a failed/cancelled/interrupted job with a faster profile (default fast)."""
    payload = _request("POST", "/api/job/retry", body={"id": job_id, "profile": profile})
    return {
        "job": _trim_job(payload["job"]),
        "retry_of": payload.get("retry_of"),
    }


@mcp.tool()
def list_takes(project: str) -> dict[str, Any]:
    """List takes per shot: output, prompt snapshot, seed, profile, refs and accepted state."""
    detail = _detail(project)
    return _request("GET", "/api/takes", params={"project": detail["path"]})["takes"]


@mcp.tool()
def accept_take(project: str, shot_id: str, take_id: str, accepted: bool = True) -> dict[str, Any]:
    """Mark one take as accepted (or clear it); other takes in the shot are unaccepted."""
    detail = _detail(project)
    return _request("POST", "/api/take/accept", body={
        "project": detail["path"],
        "shot_id": shot_id,
        "take_id": take_id,
        "accepted": accepted,
    })


@mcp.tool()
def delete_take(project: str, shot_id: str, take_id: str, delete_file: bool = False) -> dict[str, Any]:
    """Delete a take record; set delete_file=true to also remove its output/contact files."""
    detail = _detail(project)
    return _request("POST", "/api/take/delete", body={
        "project": detail["path"],
        "shot_id": shot_id,
        "take_id": take_id,
        "delete_file": delete_file,
    })


@mcp.tool()
def rerun_take(project: str, shot_id: str, take_id: str, seed: int | None = None) -> dict[str, Any]:
    """Resubmit from a take's prompt snapshot, refs, previz and settings; new seed by default."""
    detail = _detail(project)
    body: dict[str, Any] = {
        "project": detail["path"],
        "shot_id": shot_id,
        "take_id": take_id,
    }
    if seed is not None:
        body["seed"] = seed
    payload = _request("POST", "/api/take/rerun", body=body)
    return {
        "job": _trim_job(payload["job"]),
        "take_id": payload.get("take_id"),
    }


@mcp.tool()
def chain_shot(project: str, shot_id: str, take_id: str = "", idea: str = "") -> dict[str, Any]:
    """Create the next shot from a shot/take, using its last 20 frames as ref video.

    Does not submit generation. The new shot is appended to show.json with
    mode=ref2va, the same refs/resolution/profile, and a prompt copied from the
    source (or generated from idea). Ask the human to review it, then submit.
    """
    detail = _detail(project)
    show_path = str((Path(detail["path"]) / str(detail.get("default_show"))).resolve())
    body: dict[str, Any] = {
        "project": detail["path"],
        "show": show_path,
        "shot_id": shot_id,
    }
    if take_id.strip():
        body["take_id"] = take_id.strip()
    if idea.strip():
        body["idea"] = idea.strip()
    payload = _request("POST", "/api/shot/chain", body=body)
    return {
        "shot_id": payload.get("shot_id"),
        "source_shot": payload.get("source_shot"),
        "source_take": payload.get("source_take"),
        "chain_reference": payload.get("chain_reference"),
        "show": payload.get("show"),
    }


@mcp.tool()
def list_assets(project: str) -> dict[str, Any]:
    """List a project's assets (reference, previz, prompt, output) with used_by and related_ids lineage."""
    detail = _detail(project)
    return _request("GET", "/api/assets", params={"path": detail["path"]})["view"]


if __name__ == "__main__":
    mcp.run()
