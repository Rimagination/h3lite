# H3Lite 更新说明

## 0.2.1（2026-11-30）— 本地工作台与 Take 工作流

0.2.1 把 H3Lite 从“插件 + CLI”推进到可日常使用的本地工作台；生成链路、提示词合同和模型行为不变。

### 新增

| 项目 | 变化 |
|---|---|
| 本地工作台 | `workbench/`：项目 / 镜头 / Take / 参考图与白模 / 提交队列 / 成片预览；ComfyUI 只做后台执行 |
| Take 工作流 | 每次成功出片保存为 Take；2～4 条并排比较、标记采用、基于某条重跑、删除（可选删文件）；重复提交不覆盖旧 Take |
| 素材入口 | 新建项目或镜头资产页上传/拖拽参考图、白模视频、previz manifest；自动写入 `show.json` 并切换 Ref2VA |
| 队列与恢复 | 同一时间一条任务、ComfyUI 队列守卫、取消、profile 动态超时、失败用 fast 重试；工作台重启后对账未结束任务 |
| 接下一镜 | 取上一镜最后 20 帧抽成 chain 参考视频，追加新的 Ref2VA 镜头并复用参考/分辨率/profile |
| Agent 接入 | 内置 AI 助理（OpenAI 兼容模型，仅建/改草稿）与 MCP 工具：项目、提示词、镜头、Take、队列、提交 |
| 工作台文档 | 根 README / 英文 README / `workbench/README.md` 提供可直接交给 agent 的启动提示 |

### 同期插件更新

| 项目 | 变化 |
|---|---|
| ShotSpec / CameraRig | 景别、机位、运镜参数化；按主体高度与垂直视场标定距离 |
| 多机位 previz | `whitemodel_multicam.py` 一场景多机位批渲染，输出 master/proxy/contact 与 3 列总览 |
| previz manifest | 相机参数、帧数、fps、代理规格、SHA-256；`h3-generate` / showrunner 支持 `--previz-manifest` + `--previz-shot` |
| ref-video 验收修复 | 只接受 ComfyUI `type == "output"`，避免把 `LoadVideo` 输入预览当成成片 |
| 白模配色边界 | 四组颜色 A/B 与交换测试：颜色不是身份通道，默认中性灰 |
| 分镜表 | `h3-director/scripts/shot_table.py` 支持分镜表 ↔ ShotSpec 双向转换，含过肩/前景主体参数 |

### 安装

- **Qoder**：下载本 Release 的 `h3lite-0.2.1.zip`，按插件安装说明配置。
- **DeepSeek Harness**：使用 `dsh-plugin/` 的 `h3lite@0.2.1` bundle。
- **其他 Agent / 工作台**：直接使用仓库里的 `workbench/`；完整启动提示见根 README。

本 Release 不包含任何生成视频、参考图、项目文件夹、`jobs.json`、预览或密钥。


## 0.2.0（2026-11-26 更新）— 新任务路径、Blackwell 风险与 DSH 适配

0.2.0 持续更新：处理 GitHub issue #19 与 #20；不改生成图、不改采样参数。

### 修复与新增

| 项目 | 变化 |
|---|---|
| 机器级路径 | 新增 `~/.h3lite/config.json`（`comfyui` 字段）、`H3LITE_COMFYUI`、`H3LITE_CONFIG`；解析顺序 `--comfyui` → env → config → `<project>/ComfyUI` → `~/ComfyUI` |
| 医生写配置 | `h3_doctor.py --write-config` 校验 `main.py` + `models/` 后原子写入配置；报告新增 `comfyui.source` 与 `comfyui.config` |
| 生成器/ showrunner | 未传 `--comfyui` 时自动读取 env/config；dry-run 新增 `comfyui_source`、`runtime_warnings` |
| Blackwell 守卫 | 50 系 + `w4a8/int8/convrot` DiT → 医生 `blackwell_quantized.status=risk`，预检 `checks.blackwell_quantized`，生成器打印警告 |
| DSH 适配 | 新增 `dsh-plugin/`：六个 skill + 四个原生工具 `h3_generate/h3_status/h3_doctor/h3_list_runs`；`npm pack` 自包含，可作为 `h3lite@0.2.0` 发布 |
| 通用化 | 路径/文档去掉 Qoder 单一宿主措辞；同一套 `skills/` 可用于 Qoder、DSH、Claude Code、Codex、ZCode；MCP server 同步支持 `--ref-video` 和 `video_vae` |
| 文档 | `deployment-matrix.md` 新增 Blackwell 专节、上游链接、文本影响测试与 fp8 DiT 单变量绕行；`component-sets.md` 标明 Set C 在 sm_120 未验证 |

### 2026-11-29 知识回写

| 项目 | 变化 |
|---|---|
| 白模配色边界 | 新增 `h3-whitemodel/references/color-identity.md`；纯灰/双灰/双色/颜色交换四组实测：颜色不是身份通道，H3 按提示词+参考图重新上色；SKILL 增加「角色配色：默认中性灰」与失败模式；README 增加指引 |
| ref-video 验收修复 | `h3_generate.py` 的 `resolve_output_paths` 只接受 `type: "output"`，避免 `LoadVideo` 输入预览被当成成片；三份副本同步，新增 `tests/test_ref_video_outputs.py` |
| ShotSpec 镜头库 | 新增 `shot_spec.py` / `camera_rigs.py` / `whitemodel_multicam.py` / `previz_manifest.py`；景别按主体高度 + 垂直视场标定；一场景多机位批渲染；manifest 记录相机参数/SHA/代理；`h3-generate` 与 showrunner 均支持 `--previz-manifest/--previz-shot`；show.json 支持顶层 `previz_manifest` + 镜头 `previz_shot`；多机位输出 3 列 `multicam_grid.jpg` 总览；`--preview` 一帧预览；`previz_diff.py` 版本 diff；代理规格守卫；`follow_target` 跟随移动主体、`foreground_object` 真过肩；`h3_post_provenance.py` 交付溯源；`h3-director/scripts/shot_table.py` 分镜表↔ShotSpec 双向转换（过肩行支持 `--foreground-object`）；`references/shot-spec.md` + 38 个回归测试 |

### 边界

- #19 的应用层“未安装”弹窗不归插件管；插件侧保证新任务能读到机器级路径，不再走到下载 11–15 GB 包的分支。
- #20 根因在上游 comfy-kitchen convrot 内核；H3Lite 只警告、给绕行，不硬拦、不声称修复。
- 0.2.0 不另起补丁版本号；GitHub release 仍为 v0.2.0，发布资产需随仓库更新。

## 0.2.0 初版（2026-11-25）— 插件化生产版（含 Sol VAE 修复）

这是 H3Lite 从“单体 H3 Lite skill”升级为“Qoder 生产插件”的第一个大版本。线上 `Rimagination/h3lite` 仍停留在单体 `SKILL.md`（最后提交 `9bafafa`，2026-08-24）；0.2.0 把本地验证过的生产链路收敛为六个 skill 的插件，并把 Sol VAE 的 128px 接缝发现一并入库。

### 新能力

| 能力 | 变化 |
|---|---|
| **六 skill 插件架构** | 单体 `SKILL.md` 拆成 `h3-workstation / h3-prompt / h3-director / h3-generate / h3-post / h3-whitemodel`，每个 skill 自包含 SKILL/references/scripts/assets |
| **Set C 生产路线** | Sol INT8 VAE、原生 `BlockSparseAttention`、Pika lite LoRA；6 个自钉模板（speed640 / t2va768 / quality864 / i2va768 / fl2va768 / ref2va768）；16 GB 自动路由 |
| **Set C 资产分发** | 夸克网盘 core/ref2va 两包；`h3_setc_assets.py` 校验四个模型完整 SHA-256 并生成 `component_manifest.json` |
| **开拍前合同** | `show.json` / `canon.json`、镜头卡、参考包冻结、`h3_show_init.py`、`h3_show_validate.py`；先校验再占 GPU |
| **批量 showrunner** | `h3_showrunner.py` 一次校验、逐镜 `--queue-only`、逐镜验证、`--resume/--only/--force`；`h3_generate.py --show-spec` 自动门禁 |
| **原生参考视频** | `h3_generate.py --ref-video` 自动接 `LoadVideo → GetVideoComponents → ref_videos.ref_video_N`；白模 proxy 直喂 Ref2VA |
| **白模预演** | 第 6 个 skill：静态白模、单镜白模视频、室内三镜 previz、12fps motion proxy、360° 环绕验收、上下对比 QA |
| **Blender 集成** | headless bpy 脚本 + 通用 `blender_bpy` 片段适配 + 可选 `mcp-for-blender`；`blender_scene_snapshot.py --audit` 检查相机/命名/帧率/分辨率/动作 |
| **AI 控 Blender playbook** | 从 `arjun988/blender-skills`、`ahujasid/mcp-for-blender`、`blender-open-mcp`、`scenario-labs/blender-plugin` 提炼的镜头简报、相机先匹配、几何分层、截图对比循环、MCP 协议与 H3 交接 |
| **FaceRefine 经验** | 实验性修脸 reference：已知 bug、wobble/接缝指标、身份拒绝案例与止损线；明确“没有完美方案”，不默认套 |
| **final-lite 画布** | 1184×672 / 1152×640 三臂 A/B 协议与单镜实测；1184 约 −40% 墙钟，未晋升 auto |
| **缓存/QA 复用** | `h3_cache.py` 文件指纹、显式 key/TTL JSON 缓存、成功命令输出回放；只缓存可复算报告 |
| **视频 VAE 质量档** | `h3_grid_check.py` 测 128px 接缝；`h3_generate.py --video-vae` / fastpath / showrunner 支持单变量换 fp16 视频 VAE |
| **声音与后期** | `h3_voice_audit.py`、VOICE 块、选角声学距离、参考音频、字幕/响度/放大/交付规则补齐 |

### Sol VAE 128px 接缝（2026-11-25 同日追加）

- `minimax_h3_sol_vae_int8_convrot` 在 x/y=128n 留下固定接缝；v3b 1344×768 / 124 帧实测 x 1.369×、y 1.643×，x 124/124 帧、y 123/124 帧超阈值；v2/v3 同周期。
- 根因：Sol 解码器 16×16 token 局部窗口 + 半窗移位，对应 128px 主网格、64px 半移位；ComfyUI #17429 同症状；Sol fp16 也有同样接缝；不是 tiled decode、播放器或 H.264 几何。
- 单变量修复：只把视频 VAE 换成 `minimax_h3_video_vae_fp16.safetensors`；x −13.5%、y −27.2%，y 薄线 1.359×→0.996×；动作/角色/构图/音轨不变。
- 策略：Sol INT8 定位预览/速度档；平滑背景、大色块或舞台类最终交付先跑 `h3_grid_check.py`，`suspected` 时只换 fp16 视频 VAE；不要换 Sol fp16。
- `h3_grid_check.py` 输出 profile/overlay/JSON，判定 clean/residual/suspected；`--fail-on-suspected` 可做门禁。

### 与线上 H3 Lite 的差异

| 项目 | 线上 | 0.2.0 |
|---|---:|---:|
| 形态 | 单体 `SKILL.md` | 6 个 skill 的 Qoder 插件 |
| 文件数 | 78 | 84（含 LICENSE、CHANGELOG） |
| references | 11 | 32 |
| 工作流 | 6 个 W4A8 | 12 个：6 W4A8 + 6 Set C |
| 核心脚本 | 11 | 11 个核心 + showrunner / 白模 / 资产 / 缓存 / 网格 QA 等新增 |
| `h3_generate.py` | 1615 行 | 1895 行 |
| `h3_fastpath.py` | 861 行 | 1155 行 |
| `component-sets.md` | 117 行 | 452 行 |

线上仍保留 `docs/` 站点、示例视频、hero、tests 等展示/开发资产；插件包有意不带这些大文件，但已补回 `LICENSE`。

### 验证

- 6 个 skill、84 个文件、0 个坏链、Python 全量编译通过
- Set C 自动路由静态矩阵 16 项通过
- showrunner / `--show-spec` 正负例通过
- `--ref-video` dry-run 正例、非 Ref2VA 负例通过
- `h3_setc_assets.py` 对 staging 包四个模型完整 SHA-256 校验 4/4 通过
- `h3_cache.py` fingerprint/put/get/run/prune 冒烟通过
- Blender 4.5.9 headless：scene JSON、1 帧 smoke、`--audit` 正例与 `--fail-on-warnings` 负例通过
- MCP 实测：`mcp-for-blender` addon 2.0 / server 1.30.0 / protocol 16，`get_scene_info`、`execute_blender_code`、`look` 均通
- `h3_grid_check.py`：v3b suspected（x 1.369× / y 1.643×）；v3c residual（x 1.184× / y 1.196×）
- `--video-vae` dry-run：node 4 变 fp16 VAE，node 5 音频 VAE 不变；showrunner 命令包含 `--video-vae`

### 已知边界

- Sol INT8 VAE 可能有 128px 网格；fp16 VAE 是减轻不是完全消除（v3c residual 1.184/1.196）。
- FaceRefine 是实验性方案，身份/画风/几何不对时应重生成，不用贴回。
- 1184×672 只是单镜 final-lite 候选，未进 auto，也未替代 1344×768 终版。
- MCP 需要 Blender GUI + addon + uvx；socket 无认证，只在本机 localhost 使用。
- 481 帧单段仍禁止提交；16 GB 卡不要并行两条 H3。
- Set C 必须先装 Set B；Ref2VA 才加 ref2va 资产。
- 连续第二条 H3 任务前，若出现过 ClipProj `_encode` access violation，用干净 ComfyUI 进程重启再提交。

## 历史版本

- **0.1.7**：社区 AI 控 Blender playbook；`blender_scene_snapshot.py --audit`。
- **0.1.6**：Blender 集成适配（headless bpy / blender_bpy / 可选 MCP）；场景快照 smoke。
- **0.1.5**：final-lite 单镜 A/B（1184×672 −39.9%；1152 一次 ClipProj 崩溃）；旧输出归档释放 E 盘。
- **0.1.4**：Set C 资产校验与 manifest；final-lite A/B 协议；`h3_cache.py` 与缓存策略。
- **0.1.3**：FaceRefine 实验记录、已知 bug 与止损线。
- **0.1.2**：原生 `--ref-video`；showrunner 支持白模 proxy。
- **0.1.1**：第一个 GitHub 对齐的插件版本；六 skill 拆分、Set C、16 GB 自动路由、show contract、白模与声音一致性。
