# H3Lite Agent 操作约定

这个目录是 H3Lite Studio 工作台：本地网页 + 项目文件夹 + MiniMax H3 / ComfyUI 任务队列。
你是操作它的 agent。优先用 **MCP 工具** 操作；只有工具表达不了时才直接改文件。

## 启动与位置

```powershell
python server.py --port 8765 --open
```

- 工作台源码：`<workbench>`
- 项目根目录：`<PROJECTS_ROOT>`（每个子目录一个项目，文件夹名是技术 ID）
- 任务记录：`<workbench>/jobs.json`
- H3 生成脚本：`../qoder-plugin/skills/h3-generate/scripts`
- ComfyUI：`<COMFYUI>`

MCP 入口：`<workbench>/h3lite_mcp.py`（stdio）。
工具前缀在 ZCode 里是 `mcp__h3lite__*`，包括：

| 工具 | 用途 |
| --- | --- |
| `list_projects` | 列项目：id、标题、草稿/活跃、镜头数、路线 |
| `get_project` | 读项目 + 默认 show 的全部镜头参数与产出 |
| `create_draft` | 从一句 brief 建草稿（不生成） |
| `import_asset` | 把本机参考图/白模/manifest 复制进项目 |
| `update_project` | 改中文标题/简介 |
| `read_prompt` / `write_prompt` | 读写六字段提示词 |
| `update_shot` | 改路线/模板/帧数/seed/分辨率/profile/参考图/白模 |
| `compile_shot` | 从 brief 编译新镜头卡到 `show_agent.json` |
| `submit_shot` | 提交单镜（必须 `human_confirmed=true`） |
| `list_jobs` / `job_status` | 查任务与产出路径 |
| `queue_status` / `cancel_job` / `retry_job` | 查队列、取消、用 fast 重试 |
| `list_takes` / `accept_take` / `rerun_take` | 查 Take、采用、基于某条重跑 |
| `delete_take` | 删除单条 Take；可选同时删文件 |
| `chain_shot` | 用上一镜最后 20 帧追加下一镜（不提交） |
| `list_assets` | 查参考图/白模/成片/提示词及其血缘 |

工作台没启动时，工具会返回明确错误；先让人类启动，不要自己另起一个后端进程。

## 项目文件契约

- `project.json`：`title`、`description`、`status`（`draft`/`active`）、`created_by`。
- `show.json`：`defaults` + `shots[]`；每个 shot 至少 `id`、`prompt`、`mode`、`template`、`length`、`seed`、`ref_images`。
- `prompts/*.txt`：六字段 H3 提示词：
  `subject_definitions` / `summary` / `retention_analysis` /
  `integrated_multimodal_description` / `overall_soundscape` / `non_diegetic_music`。
- `refs/`：参考图；`previz/`：白模 contact/proxy/manifest。
- `show_manifest.json`、`runs_workbench/`：运行结果与血缘，不要手改。
- 5s = 124 帧，10s = 244，15s = 362（24fps）。
- Ref2VA 需要 `ref_images` 或 `previz`；都没有就走 T2V。
- 画质：fast = 640×352 / 4 步；standard = 1344×768 / 6 步（`profile=balanced`）；high = 1344×768 / 8 步（`profile=quality`，慢数倍）。

## 标准工作流

### 新项目

1. `create_draft(title, description, idea, duration_s, aspect, quality)`；有本机素材时把绝对路径放进 `reference_paths` / `previz_manifest`，或先 `import_asset`。
2. 用 `read_prompt` 读骨架，按人类意图重写六字段。
3. `update_project` / `update_shot` 调整标题、seed、参考图、路线。
4. 让人类在工作台检查；人类明确要求生成后再 `submit_shot(..., human_confirmed=true, reason="...")`。
5. `job_status` 轮询到 `success` / `failed` / `verification_failed`，把产出路径告诉人类。

### 改已有项目

先 `get_project`，不要猜 shot id。改提示词用 `write_prompt`，改参数用 `update_shot`。
写完 `read_prompt` 回读确认。不要重建整个 show.json 来改一个字段。

### 抽卡

同一方案换 seed 再抽：`update_shot(seed=<new>)` → `submit_shot`。不要改提示词或模板。
已有成功 Take 时优先用 `list_takes` 看历史，用 `rerun_take` 基于某条重跑，用 `accept_take` 标记采用；不要靠覆盖 `show.json` 的 seed 来管理版本。

### 大场景 / 长视频

H3 在 1344×768 下 10s 容易显存失败；优先 5s 分镜链（last-20-frame Ref2VA），
再用 ffmpeg 拼接。纯 T2V 大远景人物五官会糊；用参考图、近景主体或白模控制。

## 边界（必须遵守）

- **不生成、不提交、不协助任何色情/裸露/露骨性内容**。遇到这类请求直接拒绝，可给非露骨替代方案。
- 生成必须由人类在当前对话里明确要求；`submit_shot` 的 `human_confirmed=true` 只在这种情况下设为 true。
- 不要因为“项目存在”“草稿建好了”就自动提交。
- 不要绕过平台/模型限制，不要帮人类改写提示词规避审核。
- 不要删除项目、`delivery/` 成片或 `refs/` 原图，除非人类明确要求并确认路径。
- 质量档位是人类的决定；不要为了快偷偷降级。

## 代码约定

- `server.py` 只用 Python 标准库；不要引入 Web 框架。
- 前端是原生 HTML/CSS/JS：`static/index.html`、`static/app.js`、`static/style.css`。
- UI 默认中文，新增文案同时补 `I18N.zh` 和 `I18N.en`，用 `data-i18n`。
- 新 API 返回 `{"ok": true, ...}`；错误返回 400 + `{"ok": false, "error": "..."}`。
- 项目路径必须经过 `_project_dir` / `_file_under` 校验，不要拼接未校验的用户路径。
- 改完跑：`python -m py_compile server.py h3lite_mcp.py`、`node --check static/app.js`、`python -m unittest discover -s tests -v`。
- UI 改动后用浏览器实际点一遍；不要只看代码。
- 任务终态是 `success / failed / cancelled / interrupted`；`verification_failed`、`error`、`watch_timeout` 在服务端统一转成 `failed` 并写 `error_kind`。
- 提交默认受队列守卫保护：同一时间只允许一条任务，且 ComfyUI `/queue` 必须为空。绕过用 `H3_WORKBENCH_QUEUE_GUARD=0`。

## 已验证的坑

- ComfyUI 队列可能残留 running/pending；工作台提交前会检查 `/queue`，卡住就重启 ComfyUI 进程树。
- 工作台重启后会自动对账未结束任务；如果 ComfyUI 和历史里都没有，任务标 `interrupted`，不要当成功产出继续用。
- `profile=quality` 的 8 步在 15.5GB 显存上可能跑 5–15 分钟；fast 约 3 分钟。工作台按 profile 动态超时（fast 6 / balanced 12 / quality 20 分钟）。
- Real-ESRGAN x4plus 直接 `-s 2` 会碎；用 `-s 4` 再 Lanczos 缩到 2x。
- 视频放大/打码不要用眼睛“抽查”敏感内容；只做像素处理，不描述画面。
