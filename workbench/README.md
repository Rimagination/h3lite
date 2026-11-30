# H3Lite Workbench

A local-first AI video shot workbench for MiniMax H3 / ComfyUI.

The workbench turns one project folder into shots, prompts, reference assets, takes, runs and a film view. ComfyUI stays in the background; you work with projects, shots and takes instead of node graphs.

<p align="center">
  <img src="../docs/workbench/workbench.png" alt="H3Lite Workbench project, shot and take view" width="100%">
</p>

> This repository contains code and documentation only. No generated videos, reference images, project folders or API keys are committed.

## Features

- **Project view**: film-style player, project brief, shot/output/reference/previz counts, asset gallery.
- **Shot board**: per-shot cards with mode, template, resolution, duration, seed and status.
- **Prompt editor**: six-field H3 prompt with field jump chips and character count.
- **Shot settings**: route, template, resolution, frames, seed, profile, sampler steps, reference images, previz.
- **Reference / previz upload**: upload or drag images, white-model videos and previz manifests; attaches them to the current shot and switches to Ref2VA when appropriate.
- **Submit and queue**: one active job at a time by default, with ComfyUI queue guard, cancel, profile-aware timeout and fast retry.
- **Takes**: every successful run becomes a take; compare 2–4 side by side, accept one, rerun from a take, or delete a take (optionally deleting its files).
- **Chain**: create the next shot from the last 20 frames of a source take, with a new Ref2VA shot and the same references/settings.
- **Built-in AI assistant**: configure an OpenAI-compatible model (Base URL / API Key / Model) and let it create or edit drafts through server-side tool calls. It never submits generation.
- **MCP**: `h3lite_mcp.py` exposes projects, prompts, shots, takes, jobs and submission as MCP tools for ZCode or any MCP client.
- **Recovery**: unfinished jobs are reconciled at startup against ComfyUI history and the run manifest.

## Requirements

- Windows (the scripts use Windows paths and PowerShell for the launcher).
- Python 3.10+; the server uses the standard library only.
- A local ComfyUI instance with the MiniMax H3 workflows.
- The H3 generator scripts from this repository (`qoder-plugin/skills/h3-generate/scripts`), or `H3_WORKBENCH_SKILLS` pointing to another checkout.
- Blender is optional and only needed for white-model previz; the workbench consumes previz files.

## Quick start

From this directory:

```powershell
python server.py --port 8765 --open
```

Or:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_workbench.ps1
```

Open <http://127.0.0.1:8765/>.

### Agent quick start

> Goal: start the workbench on this Windows machine against an existing local ComfyUI installation.
>
> 1. Check `python --version` is 3.10+ and `server.py` exists in this directory.
> 2. Find the ComfyUI root (contains `main.py` and `models/`); confirm the MiniMax H3 models and workflows are installed. Ask the human for the path if unknown; do not guess.
> 3. Start ComfyUI and check `curl http://127.0.0.1:8188/queue` returns JSON.
> 4. Set `H3_WORKBENCH_COMFYUI` to the absolute ComfyUI path.
> 5. Run `python server.py --port 8765 --open` from this directory.
> 6. Verify `curl http://127.0.0.1:8765/api/queue` returns `{"ok": true, ...}`.
> 7. On failure, report the step, full error and paths checked. Do not install ComfyUI, download models or change ports without asking the human.

The default projects root is `<workbench parent>/projects`. When the workbench lives in this repository and you keep projects elsewhere, set `H3_WORKBENCH_PROJECTS`.

## Configuration

All variables are optional.

| Variable | Default |
| --- | --- |
| `H3_WORKBENCH_PORT` | `8765` |
| `H3_WORKBENCH_PROJECTS` | `<workbench parent>/projects` |
| `H3_WORKBENCH_SKILLS` | `../qoder-plugin/skills`, fallback to `../work/gallery_repo/qoder-plugin/skills` |
| `H3_WORKBENCH_COMFYUI` | `E:\MiniMax-H3\ComfyUI` |
| `H3_WORKBENCH_COMFYUI_URL` | `http://127.0.0.1:8188` |
| `H3_WORKBENCH_JOBS` | `workbench/jobs.json` |
| `H3_WORKBENCH_QUEUE_GUARD` | `1`; set `0` to allow queueing behind an active job |
| `H3_WORKBENCH_MAX_UPLOAD_MB` | `512` |
| `H3_AGENT_TOKEN` | empty; when set, Agent API requests need `X-H3-Agent-Token` |

## Project contract

```text
<PROJECTS_ROOT>/<project_id>/
  project.json          title, description, status, created_by
  show.json             defaults + shots
  prompts/*.txt         six-field H3 prompts
  refs/                 reference images / reference videos
  previz/               previz manifest, master/proxy/contact frames
  takes.json            take history and accepted/deleted flags
  show_manifest.json    last run state/output per shot
  runs_workbench/       prompt snapshots, workflow snapshots, run manifests
  archive/              old/merged project folders (not scanned)
```

Runtime files under `workbench/` (`jobs.json`, `previews/`, logs) are intentionally git-ignored.

## Agent / MCP

The workbench is both a human UI and an MCP tool server:

```powershell
python server.py --port 8765 --open
python h3lite_mcp.py
```

The MCP process is a thin stdio bridge over the local HTTP API. See [AGENT_API.md](AGENT_API.md) for the tool list, HTTP endpoints and configuration example. See [AGENTS.md](AGENTS.md) for the operating rules and project contract.

Built-in assistant and MCP boundaries:

- The built-in assistant can create/edit drafts but has no submit tool.
- MCP `submit_shot` requires `human_confirmed=true` and an explicit human request in the current conversation.
- Generation remains a human decision; agents do not auto-submit drafts.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m py_compile server.py h3lite_mcp.py
node --check static/app.js
```

## Scope

This is a local single-user workbench, not a multi-tenant service. It binds to `127.0.0.1` and has no login; do not expose it to the public internet.

The workbench does not bypass model or platform restrictions. Prompt content and generated media are the user's responsibility.
