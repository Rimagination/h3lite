# H3 Lite

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" type="image/webp" srcset="assets/readme/hero-still.webp">
    <source media="(max-width: 640px)" type="image/webp" srcset="assets/readme/hero-mobile.webp">
    <img src="assets/readme/hero-desktop.webp" alt="H3 Lite 顶部动画，MiniMax H3 与 ComfyUI 本地视频生成" width="75%">
  </picture>
</p>

<p align="center">
  <img src="assets/readme/badges.svg" alt="License MIT | Hosts Skill + MCP | Route Low-VRAM Fast" width="544">
</p>

<p align="center">
  <strong>中文</strong> | <a href="README.en.md">English</a> | <a href="https://github.com/Rimagination/h3lite/blob/v0.2.1/qoder-plugin/CHANGELOG.md#新能力">更新说明</a>
</p>

**Generate video with audio locally using MiniMax H3 and ComfyUI.** Start with text or an opening frame. H3 Lite checks your GPU before selecting a workflow. Try one short shot with a single sound cue before planning a longer sequence.

**H3 Lite 让你在自己的电脑上制作有声 AI 视频。** 告诉 AI 助手你想拍什么，或给它一张图作为开场。助手会根据你的显卡选择合适的方案，用 MiniMax H3 生成带环境声、音效或对白的片段。想做一条多镜头短片，也可以用 H3 Lite 做分镜和预演，再逐镜生成和剪辑。

<p align="center">
  <a href="#先看样片">看样片</a> · <a href="#快速开始">快速开始</a> · <a href="#硬件与模型">硬件与模型</a> · <a href="#blender-建模与预演">Blender 建模与预演</a> · <a href="#多镜头制作">短片生成工作流</a>
</p>

<a name="先看样片"></a>

## <img src="assets/readme/section-01-samples.webp" width="100%" alt="01 先看样片">

点封面播放，记得打开声音。这些是项目实际生成的片段，音轨随画面一起生成。

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://rimagination.github.io/h3lite/?video=case-red-ball"><img src="docs/gallery/case-red-ball.jpg" width="420" alt="红球弹跳样片，红球旁溅起水花"></a><br>
      <strong>红球弹跳</strong><br><sub>5 秒试跑 · 听撞击声和滚动声</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://rimagination.github.io/h3lite/?video=case-golden-retriever"><img src="docs/gallery/case-golden-retriever.jpg" width="420" alt="金毛幼犬醒来样片封面"></a><br>
      <strong>金毛幼犬醒来</strong><br><sub>分段提示 · 从睡着到醒来</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://rimagination.github.io/h3lite/?video=case-familyguy"><img src="assets/readme/case-familyguy-preview.webp" width="420" alt="四位家庭成员在客厅看电视"></a><br>
      <strong>客厅换台</strong><br><sub>图生视频 · 从指定画面开始</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://rimagination.github.io/h3lite/?video=case-starship-jump"><img src="docs/gallery/case-starship-jump.jpg" width="420" alt="女舰长站在蓝光照亮的舰桥上"></a><br>
      <strong>星舰跃迁</strong><br><sub>8 秒文生视频 · 转场和跃迁音效</sub>
    </td>
  </tr>
</table>

[打开完整画廊，查看 ZCode / Qoder 样片](https://rimagination.github.io/h3lite/) · [对比 Set A 的不同加速设置](https://rimagination.github.io/h3lite/?video=seta-lightx2v-compat)

<a name="快速开始"></a>

## <img src="assets/readme/section-02-quick-start.webp" width="100%" alt="02 生成第一条视频">

首次使用从 **Windows + NVIDIA** 开始。H3 Lite 用 ComfyUI 在本机出片，已有可用的安装就能复用。插件和模型分开安装，模型下载入口见[硬件与模型](#硬件与模型)。

### 1. 把 H3 Lite 装进你的 AI 助手

| 你用什么 | 从哪里开始 |
| --- | --- |
| **Codex / Claude Code** | 单段视频从根目录的 [`SKILL.md`](SKILL.md) 开始，保留旁边的 `scripts/`、`references/` 和 `assets/`。需要完整制作流程时，从 [六个独立 Skill](qoder-plugin/skills/) 选用所需目录。 |
| **Qoder** | 下载 [v0.2.1 插件 ZIP](https://github.com/Rimagination/h3lite/releases/download/v0.2.1/h3lite-0.2.1.zip)，按[安装说明](qoder-plugin/README.md#安装与升级)配置。 |
| **DeepSeek Harness** | 下载或克隆仓库，在 **Plugins → Add plugin** 选择本地 `dsh-plugin` 目录。[接入说明](dsh-plugin/README.md#安装到-dsh) |
| **标准 MCP 客户端** | 用 Node.js 启动随仓库提供的 MCP 服务，指向本机 ComfyUI。[启动与配置](dsh-plugin/README.md#可选标准-mcp) |

### 2. 先检查电脑，再准备模型

把下面这段话交给能访问本机文件和终端的 AI 助手。

```text
请读取 https://github.com/Rimagination/h3lite 的 README。
我想先跑通一个 5 秒、带原生声音的样片。请检查显卡、内存、磁盘和已有的 ComfyUI，
按硬件推荐组件集并复用可用环境。需要下载模型时，先告诉我大小和保存位置。
```

### 3. 生成 5 秒红球样片

这条片只需要看三件事：球有没有弹跳两次、两次撞击有没有声音、MP4 能不能正常播放。

```text
请用 H3 Lite 生成 5 秒横屏视频，640×352，使用快速档和原生音频。
固定低机位。一颗哑光红色橡胶球在灰色混凝土地面上弹跳两次，再向右滚出画面。
保留两次撞击声和滚动声，不配音乐。完成后告诉我 MP4 的位置，并检查时长、音轨和画面运动。
```

### 按手头的素材选生成方式

| 你想控制什么 | 给助手的素材 | 对应路线 |
| --- | --- | --- |
| 从文字构思一个场景 | 按时间顺序描述画面、动作和声音 | `T2VA` |
| 从指定画面接着拍 | 一张开场图，加上之后发生的事 | `I2VA` |
| 从一个画面走到另一个画面 | 首尾两张图，以及中间的动作和运镜 | `FL2VA` |
| 沿用角色、动作或音色 | 至少一张参考图，可加视频或音频，并说明各素材的用途 | `Ref2VA` |

可下载[客厅换台的原始首帧](assets/examples/h3lite-i2va-familyguy-first-frame.png)，或查看 [MiniMax 官方 Ref2VA 输入素材](https://rimagination.github.io/h3lite/?video=case-pink-lamb-reference)。[提示词写法与示例](qoder-plugin/skills/h3-prompt/references/prompt-writing.md)

<a name="硬件与模型"></a>

## <img src="assets/readme/section-03-hardware.webp" width="100%" alt="03 硬件与模型">

先按 **NVIDIA 显卡的显存**选一组模型。系统内存和工作流也会影响可用分辨率。先跑通 640×352，再尝试更大的画面。用 [`h3-workstation`](qoder-plugin/skills/h3-workstation/SKILL.md) 检查显卡、模型组件和 ComfyUI 环境。

| 你想从哪里开始 | 组件集 | 下载 |
| --- | --- | --- |
| **8 GB 显存**。在带 32 GB 内存的 RTX 4070 Laptop 上验证 | **Set A** · 低显存 | [百度网盘](https://pan.baidu.com/s/1IBlH0VY7tWGvxqMtniraow) · `4hri` |
| **16 GB 显存**。在带 32 GB 内存的 RTX 4060 Ti 上验证 | **Set B** · FP8 兼容 | [百度网盘](https://pan.baidu.com/s/1x5GGuJv0h8chApgVoDgIaQ) · `1hjx` |
| **16 GB 加速档**。先装 Set B，再加 Set C | **Set C** · 在支持的画布和组件齐全时自动启用 | [下载与校验说明](qoder-plugin/README.md#set-c-资产网盘) |

走 Set C 的 Ref2VA 路线时，再按下载说明补齐参考生成所需的权重。

### Set C 能省多少时间？

同一台 RTX 4060 Ti 16 GB 上，生成 **640×352、124 帧、4 步**的短片，记录的总耗时从 **52.68 秒**降到 **22.91 秒**。更大的画面、更长的镜头和不同硬件会改变耗时。[实测条件与其他尺寸](qoder-plugin/skills/h3-workstation/references/deployment-matrix.md#validated-16-gb-acceleration-ladder-2026-11-19-set-c-overlay)

<p align="center">
  <img src="assets/readme/set-c-timing.svg" width="100%" alt="RTX 4060 Ti 16 GB 对照测试，基线用时 52.68 秒，完整 Set C 加速用时 22.91 秒">
</p>

<details>
<summary><strong>平台边界、接缝和显存排查</strong></summary>

- **其他平台。** Apple Silicon 可参考独立的 [MLX 社区实现](https://huggingface.co/yunfengwang/mmh3turbo-bundles)。Linux + NVIDIA 与 Intel Mac 的本项目流程尚未验证。
- **平滑背景出现网格。** Set C 的 Sol VAE 可能留下 128 px 固定接缝。先跑 `h3_grid_check.py`，疑似时用 `--video-vae` 单独切换到标准 FP16 视频 VAE。[组件与实测](qoder-plugin/skills/h3-workstation/references/component-sets.md)
- **RTX 50 系出现纹理异常或提示词失效。** 先用同种子、两条提示词跑小样。量化路径异常时，按部署矩阵确认适用的 FP8 DiT 绕行方案。[Blackwell 排查](qoder-plugin/skills/h3-workstation/references/deployment-matrix.md#blackwell-and-quantized-h3-known-upstream-risk)
- **显存不足或长任务中断。** 16 GB 路线建议逐镜串行。排查同机其他 CUDA 进程和模型驻留，长视频拆成多镜并保留每镜 manifest。[显存排查](qoder-plugin/skills/h3-workstation/references/gpu-contention.md)

</details>

<a name="blender-建模与预演"></a>

## <img src="assets/readme/section-04-blender.webp" width="100%" alt="04 Blender 建模与预演">

想让相机绕过主体，或让角色沿着一条路线移动，可以先在 Blender 里用简单几何体搭出角色、道具和场景。这就是**白模**。把走位、动作和相机做成一段预演视频，再交给 H3 作为运动参考。

白模默认中性灰。实测颜色不是身份通道：把 A 涂橙 / B 涂蓝、提示词仍规定 A 蓝 / B 橙，H3 成片依旧左蓝右橙。彩色只用于人眼看 previz；身份由提示词和角色参考图负责。详见 [白模配色边界](qoder-plugin/skills/h3-whitemodel/references/color-identity.md)。

需要多个机位时，用 ShotSpec 把景别、角度、运镜和焦段写成 shot list；一个场景可以批量渲染多机位，并输出带相机参数的 `previz_manifest.json`。生成时用 `--previz-manifest --previz-shot` 直接取该镜代理。详见 [ShotSpec 与多机位 previz](qoder-plugin/skills/h3-whitemodel/references/shot-spec.md)。

<p align="center">
  <a href="https://rimagination.github.io/h3lite/?video=zcode-blender-unicorn-compare"><img src="docs/gallery/zcode-blender-unicorn-compare.jpg" width="760" alt="独角兽玩偶的上下对照，上半屏为 Blender 白模，下半屏为 MiniMax H3 生成画面"></a>
  <br>
  <a href="https://rimagination.github.io/h3lite/?video=zcode-blender-unicorn-compare"><strong>播放独角兽玩偶广播体操 · 10.8 秒</strong></a>
  <br>
  <sub>上半屏是 Blender 白模，下半屏是 H3 画面。可以对照看运镜和伸展动作。</sub>
</p>

### 在 Blender 里准备一个镜头

1. **搭出场景。** 用 [`h3-whitemodel`](qoder-plugin/skills/h3-whitemodel/SKILL.md) 摆好主体、地面和道具，先检查它们在画面里的大小和位置。
2. **排走位和机位。** 给主体动作和相机加关键帧，预览运动方向、遮挡和取景。
3. **导出预演视频。** 保留一条清楚可读的动作与运镜参考，供后续 Ref2VA 使用。另备一张角色参考图，用于引导成片中的角色外观。

把这些参考素材接进整部片的方式见[短片生成工作流](#多镜头制作)。

[Blender 工作流](qoder-plugin/skills/h3-whitemodel/SKILL.md) · [把白模视频接进 Ref2VA](qoder-plugin/skills/h3-whitemodel/references/h3-video-reference.md) · [白模配色边界](qoder-plugin/skills/h3-whitemodel/references/color-identity.md) · [ShotSpec 与多机位](qoder-plugin/skills/h3-whitemodel/references/shot-spec.md) · [画廊中的 Blender 案例](https://rimagination.github.io/h3lite/#blender-gallery)

<a name="多镜头制作"></a>
<a name="新版工作流"></a>

## <img src="assets/readme/section-05-workflow.webp" width="100%" alt="05 短片生成工作流">

**我们反复试过分镜、参考素材和生成方式，最终用这套流程自动做完了一条 3 分 25 秒的短片。**

[观看成片《隔壁的念经声，千万别让它停｜纸芝居怪谈 第1话》](https://www.bilibili.com/video/BV1j8y8zgE1H/)

给出故事、角色参考和目标时长后，Agent 会把整部片拆成一组短镜头，再逐镜生成、检查，最后剪成一条完整视频。

<p align="center">
  <img src="assets/readme/pipeline.svg" width="100%" alt="H3 Lite 短片生成工作流：分镜与设定 → 逐镜生成 → 验收与重跑 → 剪辑与交付">
</p>

### 一部短片怎么自动做完

1. **定分镜和镜头提示。** [`h3-director`](qoder-plugin/skills/h3-director/SKILL.md) 拆解故事，在 `canon.json` 固定角色、场景和声音设定，在 `show.json` 记录每镜的参考素材、目标时长和验收要求。[`h3-prompt`](qoder-plugin/skills/h3-prompt/SKILL.md) 把动作、运镜和声音写成镜头提示词。
2. **按镜头表逐镜生成。** [`h3-generate`](qoder-plugin/skills/h3-generate/SKILL.md) 先检查项目和素材，再通过 Showrunner 逐镜排队生成。输出和进度写入 `show_manifest.json`，中断后可以继续。
3. **逐镜验收。** 自动检查时长、帧数、画面运动和音轨，再按镜头计划复核角色、动作和前后衔接。
4. **剪辑和交付。** [`h3-post`](qoder-plugin/skills/h3-post/SKILL.md) 按镜头顺序剪接，处理音量和声音衔接，按需加字幕并导出成片。

### 这套框架为什么重要

模型生成有随机性，也就是常说的「抽卡」。镜头一多，角色漂移、动作偏差或声音不一致都可能带来废片和返工。统一设定与参考素材给所有镜头一个共同基准，逐镜验收能及早发现问题。遇到偏差，只调整和重跑受影响的镜头，已经通过的镜头可以继续用于剪辑。

<details>
<summary><strong>用命令行运行或续跑项目</strong></summary>

在仓库根目录运行。把示例路径换成实际 ComfyUI 目录，`--write-config` 会将其写入 `~/.h3lite/config.json`。

```powershell
python qoder-plugin/skills/h3-workstation/scripts/h3_doctor.py --comfyui "D:/MiniMax-H3/ComfyUI" --write-config
```

完成 `show.json`、`canon.json` 和参考素材准备后，下面的命令会先检查计划与参考指纹，再继续未完成的镜头。

```powershell
python qoder-plugin/skills/h3-generate/scripts/h3_showrunner.py --spec projects/ep01/show.json --strict --check-sha --resume
```

要重跑指定镜头，在命令末尾加上 `--only s03 --force`，把 `s03` 换成实际的镜头编号。

从 [`show.json` 示例](qoder-plugin/skills/h3-generate/assets/show.example.json)和[多镜项目规范](qoder-plugin/skills/h3-generate/references/show-contract.md)开始。

</details>

## 本地工作台

<p align="center">
  <img src="docs/workbench/workbench.png" alt="H3Lite Workbench 项目、镜头与 Take 界面" width="92%">
</p>

在浏览器里按项目管理镜头，从提示词、参考图和白模预演一路做到选片。生成任务由本机 ComfyUI 执行。

- **准备镜头**。编辑 H3 的六字段提示词，拖入参考图或 Blender 白模预演，设置时长、分辨率和种子。
- **生成与选片**。提交镜头后查看队列和预览。每次成功生成保存为一个 Take，可把同一镜头的多个结果并排比较，再标记采用的版本。
- **接着拍下一镜**。用已生成镜头的末尾画面建立下一镜草稿，方便做连续镜头。

> **给 agent 的启动提示（可以直接复制给 AI 助手）**
>
> 目标：在这台 Windows 机器上启动 H3Lite Workbench，并连接到已经配置好的本地 ComfyUI。
>
> 1. 检查 Python：运行 `python --version`，必须 ≥ 3.10；确认仓库根目录下有 `workbench/server.py`。
> 2. 找到 ComfyUI 根目录（包含 `main.py` 和 `models/`），确认 MiniMax H3 模型、节点和工作流已可用。不知道路径就问人，不要猜。
> 3. 启动 ComfyUI，默认监听 `http://127.0.0.1:8188`；用 `curl http://127.0.0.1:8188/queue` 确认返回 JSON。
> 4. 在 PowerShell 里把实际路径写入环境变量：
>
>    ```powershell
>    $env:H3_WORKBENCH_COMFYUI = 'D:\AI\ComfyUI'
>    ```
>
> 5. 在仓库根目录启动工作台：
>
>    ```powershell
>    python .\workbench\server.py --port 8765 --open
>    ```
>
> 6. 验证：`curl http://127.0.0.1:8765/api/queue` 返回 `{"ok": true, ...}`，浏览器应打开 `http://127.0.0.1:8765/`。
> 7. 如果失败：报告失败步骤、完整错误和已检查的路径；只有缺少路径、模型、Key 或权限时才问人。不要自行安装 ComfyUI、下载模型或更换端口。
>
> `D:\AI\ComfyUI` 只是示例，必须替换成实际目录。项目存放位置、ComfyUI 地址和 MCP 接入见[工作台使用指南](workbench/README.md)。

## 文档与许可

- [模型与节点清单](qoder-plugin/skills/h3-workstation/references/component-sets.md) · [部署矩阵](qoder-plugin/skills/h3-workstation/references/deployment-matrix.md) · [视频放大与交付](qoder-plugin/skills/h3-post/references/video-upscale.md)
- [MiniMax H3 官方仓库](https://github.com/MiniMax-AI/MiniMax-H3) · [ComfyUI 官方教程](https://docs.comfy.org/tutorials/video/minimax/minimax-h3) · [GitHub Issues](https://github.com/Rimagination/h3lite/issues)

本仓库使用 [MIT License](LICENSE)。MiniMax 权重、ComfyUI 和第三方节点各自适用其上游许可证。

感谢 [LINUX DO](https://linux.do/) 的佬友在项目早期分享使用体验和实测反馈。

## 作者名片

<p align="center">
  <a href="assets/readme/author-card.webp">
    <img src="assets/readme/author-card.webp" alt="川柏同学的名片，含 GitHub Rimagination 和个人微信二维码" width="800">
  </a>
</p>

## Star History

<p align="center">
  <a href="https://www.star-history.com/?repos=Rimagination%2Fh3lite&amp;type=date&amp;legend=top-left">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Rimagination%2Fh3lite&amp;type=date&amp;legend=top-left&amp;theme=dark">
      <img alt="H3 Lite GitHub Star 增长曲线" src="https://api.star-history.com/svg?repos=Rimagination%2Fh3lite&amp;type=date&amp;legend=top-left" width="720">
    </picture>
  </a>
</p>

[查看交互版 Star History](https://www.star-history.com/?repos=Rimagination%2Fh3lite&type=date&legend=top-left)
