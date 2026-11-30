# H3Lite Agent 接入

工作台支持三种接入方向。给人用的主路径是**工作台内置助理**（工作台主动接第三方模型）；给外部 agent 用的主路径是 **MCP**：

| 方式 | 适合 | 能力 | 提交 |
| --- | --- | --- | --- |
| **内置 AI 助理** | 在工作台里直接对话的人 | 建草稿、改项目/提示词/镜头、查任务/资产 | 无提交工具；人点「一键提交」 |
| **MCP（外部 agent）** | ZCode、Claude Desktop、任何 MCP 客户端 | 列项目、读项目、建草稿、改提示词、改镜头、编译、查任务、查资产 | `submit_shot`，需 `human_confirmed=true` 且人类当前明确要求生成 |
| HTTP 草稿 API | 没有 MCP 的自定义客户端 / 无人值守集成 | 建草稿、改项目/提示词/镜头 | 无提交端点，人类在工作台点「一键提交」 |

## 内置 AI 助理（工作台接入模型）

左下角「AI 助理」打开对话面板。首次使用填：

- **Base URL**：OpenAI 兼容 API 根地址，例如 `https://api.deepseek.com/v1`
- **API Key**
- **Model**：例如 `deepseek-chat`
- Temperature / Max tokens

配置保存在本机 `assistant_config.json`，`GET /api/assistant/config` 只返回掩码。模型必须支持 OpenAI 的 tools/function calling。

工作台在服务端跑工具循环（最多 6 轮），把模型返回的 tool_calls 落到项目文件上：

```text
list_projects / get_project
create_draft / update_project
read_prompt / write_prompt
update_shot
list_jobs / job_status / list_assets
```

**没有提交工具**：助理只创建/修改草稿；生成仍由人在工作台点「一键提交」。

接口：

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/assistant/config` | 读模型配置（Key 掩码） |
| POST | `/api/assistant/config` | 保存 Base URL / Key / Model / 参数 |
| POST | `/api/assistant/test` | 用当前输入测试连接，不保存 |
| POST | `/api/assistant/chat` | `{message, history, project, shot_id}`，返回 reply + tool_trace + projects |

## 队列与任务恢复

- 提交默认受队列守卫保护：同一时间只允许一条任务，且 ComfyUI `/queue` 必须为空；冲突返回 409。
- `GET /api/queue` 返回工作台活动任务和 ComfyUI running/pending prompt id。
- `POST /api/job/cancel`（`{id}`）中断当前任务并标记 `cancelled`。
- `POST /api/job/retry`（`{id, profile}`）用当前项目/镜头重新提交，默认 `profile=fast`。
- `GET /api/takes?project=<project>` 读项目 Take；`POST /api/take/accept`（`{project, shot_id, take_id, accepted}`）标记采用；`POST /api/take/rerun`（`{project, shot_id, take_id, seed?}`）基于某条 Take 重跑；`POST /api/take/delete`（`{project, shot_id, take_id, delete_file?}`）删除单条 Take。
- `POST /api/shot/chain`（`{project, show, shot_id, take_id?, idea?}`）用源镜头最后 20 帧创建一个新的 Ref2VA 镜头；只改 show.json，不提交生成。
- `POST /api/upload?project=...&kind=ref|previz|previz_manifest&name=...` 直接发二进制文件；`POST /api/asset/import`（`{project, source, kind}`）复制本机文件。上传后可用 `update_shot` 的 `ref_images` / `previz_manifest` / `white_model` 挂到镜头。
- 工作台重启会自动对账未结束任务：成功出片补 `success`，丢失任务标 `interrupted`。
- 终态：`success / failed / cancelled / interrupted`；失败时看 `error_kind`（`timeout / no_output / verification_failed / submit / status / restart_lost` 等）。

## 外部 Agent：MCP 接入

MCP 服务器：`D:\H3lite\workbench\h3lite_mcp.py`（stdio），它是工作台 HTTP API 的薄桥接，和网页共享同一份项目与任务状态。

工作台需要先启动：

```powershell
python D:\H3lite\workbench\server.py --port 8765 --open
```

### ZCode 配置

本工作区已经写入 `.zcode/config.json`；新开一个 ZCode 会话后工具会以 `mcp__h3lite__*` 出现。

其他工作区手动加入：

```json
{
  "mcp": {
    "servers": {
      "h3lite": {
        "type": "stdio",
        "command": "D:\\Program Files\\Python\\python.exe",
        "args": ["D:\\H3lite\\workbench\\h3lite_mcp.py"],
        "env": {
          "H3_WORKBENCH_URL": "http://127.0.0.1:8765"
        },
        "timeoutMs": 60000
      }
    }
  }
}
```

Claude Desktop 等用 `mcpServers` 顶层键的客户端：

```json
{
  "mcpServers": {
    "h3lite": {
      "command": "D:\\Program Files\\Python\\python.exe",
      "args": ["D:\\H3lite\\workbench\\h3lite_mcp.py"],
      "env": {"H3_WORKBENCH_URL": "http://127.0.0.1:8765"}
    }
  }
}
```

工作台左下角「Agent 接入」会读取 `/api/agent/integration`，展示并复制当前机器可用的配置。

### 工具

| 工具 | 作用 |
| --- | --- |
| `list_projects` | 列项目：文件夹 id、标题、草稿/活跃、镜头数、路线、参考图/白模 |
| `get_project` | 读项目元数据 + 默认 show 的全部镜头参数、状态、产出 |
| `create_draft` | 从 title/description/idea/时长/画幅/质量建草稿，不生成 |
| `import_asset` | 把本机 ref/previz/manifest 复制进项目 |
| `update_project` | 改中文标题/简介，省略的字段保持不变 |
| `read_prompt` / `write_prompt` | 读写六字段提示词；空路径默认第一镜 |
| `update_shot` | 改路线/模板/帧数/seed/分辨率/profile/参考图/白模 |
| `compile_shot` | 从 brief 编译新镜头卡到 `show_agent.json` |
| `submit_shot` | 提交单镜；必须 `human_confirmed=true` |
| `list_jobs` / `job_status` | 列任务 / 查单任务进度、错误、产出 |
| `queue_status` / `cancel_job` / `retry_job` | 查队列 / 取消任务 / 用 fast 重试 |
| `list_takes` / `accept_take` / `rerun_take` | 查 Take / 标记采用 / 基于某条重跑 |
| `delete_take` | 删除单条 Take；可选同时删文件 |
| `chain_shot` | 用上一镜最后 20 帧追加下一镜（不提交） |
| `list_assets` | 查参考图/白模/成片/提示词及 `used_by` 血缘 |

### 推荐工作流

1. `list_projects` / `get_project` 了解现状；
2. 新内容用 `create_draft`，已有内容用 `write_prompt` + `update_shot`；
3. 写完 `read_prompt` 回读，确认六字段和意图一致；
4. 人类明确说“提交/生成/跑”后，调用 `submit_shot(human_confirmed=true, reason="...")`；
5. `job_status` 轮询到 `success` / `failed` / `verification_failed`，把产出路径回报给人类。

### 提交边界

- `submit_shot` 默认 `human_confirmed=false`，此时直接报错，不会入队。
- 只有人类在当前对话里明确要求生成时才传 `true`；不要因为“草稿建好了”就自动提交。
- 不要生成、提交或协助色情、裸露、露骨性内容。
- MCP 工具调用会出现在 agent 会话里，人类能看到提交动作和 `reason`。

## HTTP 草稿 API

入口：

```text
GET http://127.0.0.1:8765/api/agent/schema
```

**这个 API 只创建/编辑草稿，没有提交端点。** 提交由人类在工作台点击「一键提交」。

### 认证（可选）

默认只绑定 `127.0.0.1`，无 token。需要时启动前设置：

```powershell
$env:H3_AGENT_TOKEN = "your-token"
python server.py --port 8765
```

之后所有 `/api/agent/*` 请求带：

```text
X-H3-Agent-Token: your-token
```

### 端点

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/agent/projects` | 项目列表（含草稿状态） |
| GET | `/api/agent/project?path=<项目>` | 项目、show、镜头、运行状态 |
| POST | `/api/agent/project/draft` | 从一句 brief 创建项目草稿 |
| POST | `/api/agent/project/meta` | 修改项目名 / 简介 |
| POST | `/api/agent/prompt` | 修改提示词文件 |
| POST | `/api/agent/shot` | 修改镜头参数 |
| GET | `/api/agent/integration` | MCP 配置、工具清单、接入提示词 |

### 创建草稿

```json
{
  "title": "示例项目",
  "description": "一个角色在雨夜巷口停下，抬头看向楼上的灯。",
  "idea": "成年男性外卖员，雨夜，霓虹巷口，停下电动车，抬头看向楼上一盏暖灯；5 秒，冷蓝雨夜与暖黄窗口对比。",
  "duration_s": 5,
  "aspect": "16:9",
  "quality": "standard"
}
```

```bash
curl -X POST http://127.0.0.1:8765/api/agent/project/draft \
  -H "Content-Type: application/json" \
  --data-binary @brief.json
```

返回：

```json
{
  "ok": true,
  "project": { "name": "draft_YYYYMMDD_HHMMSS", "title": "示例项目", "status": "draft" },
  "show": { "path": ".../show.json", "shots": [...] },
  "decision": { "mode": "t2v", "template": "h3_c_t2va768", "length": 124 }
}
```

创建完成后，人类打开项目，可以改：

- 项目名 / 简介；
- 提示词；
- 路线 / 模板 / 画幅 / 帧数 / seed / profile；
- 参考图（项目 `refs/` 里的图片）。

然后点击「一键提交」。提交后项目状态从 `draft` 变为 `active`。

### 参考图

Agent 创建草稿时可以传本地绝对路径，服务器会复制到项目 `refs/`：

```json
{
  "title": "角色测试",
  "idea": "...",
  "reference_paths": [
    "/path/to/face.png",
    "/path/to/body.png"
  ]
}
```

只接受 `.png/.jpg/.jpeg/.webp`。

### 修改镜头

```json
{
  "project": "<PROJECTS_ROOT>/draft_YYYYMMDD_HHMMSS",
  "show": "<PROJECTS_ROOT>/draft_YYYYMMDD_HHMMSS/show.json",
  "shot_id": "s01",
  "mode": "ref2va",
  "template": "h3_c_ref2va768",
  "resolution": "1344x768",
  "length": 124,
  "seed": 20261201,
  "profile": "quality",
  "ref_images": ["refs/face.png", "refs/body.png"]
}
```

### 修改提示词

```json
{
  "path": "<PROJECTS_ROOT>/draft_YYYYMMDD_HHMMSS/prompts/s01.txt",
  "text": "subject_definitions: ...\nsummary: ...\n..."
}
```

## 相关文档

- [AGENTS.md](AGENTS.md)：agent 的操作约定、项目文件契约、边界和踩坑记录
- [README.md](README.md)：启动、界面和人工工作流
