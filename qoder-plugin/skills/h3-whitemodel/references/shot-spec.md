# ShotSpec 与多机位 previz

ShotSpec 把「景别 / 角度 / 运镜 / 焦段 / 主体 / 时长」变成一份可校验的 JSON。
同一份 spec 同时驱动：

1. Blender 相机（`camera_rigs.py`）；
2. H3 提示词里的镜头语言片段（`shot_spec.prompt_fragment()`）；
3. 下游交接的 `previz_manifest.json`。

这样白模、提示词和 manifest 不会各写一套机位。

---

## 1. 最短用法

```bash
# 1) 校验 + 看提示词片段
python skills/h3-whitemodel/scripts/shot_spec.py --check shots.json
python skills/h3-whitemodel/scripts/shot_spec.py --print-prompt shots.json

# 2) 打开已有场景，一次渲染多个机位
blender -b scene.blend --python skills/h3-whitemodel/scripts/whitemodel_multicam.py -- \
  --shots shots.json --outdir D:/work/multicam \
  --ffmpeg E:/MiniMax-H3/ComfyUI/ffmpeg.exe \
  --ffprobe E:/MiniMax-H3/ComfyUI/ffprobe.exe

# 3) 验收 manifest
python skills/h3-whitemodel/scripts/previz_manifest.py --verify D:/work/multicam/previz_manifest.json
```

`whitemodel_multicam.py` 不改场景内容；它只创建机位、设帧范围、渲染、编码、出接触表和 manifest。每个 shot 有自己的相机对象和关键帧，`--save-blend` 可以把多机位场景存下来。

现有程序化脚本（`whitemodel.py` / `whitemodel_video.py` / `whitemodel_indoor.py`）都支持 `--save-blend`：先搭一次场景并保存 `.blend`，再用 `whitemodel_multicam.py` 换机位，不必重建角色和道具。

---

## 1.1 从导演分镜表生成

`h3-director` 的 9 列分镜表可以直接转成 shot list：

```bash
python ../h3-director/scripts/shot_table.py   --from-table storyboard.md --target-object Opponent --foreground-object Hero --out shots.json
```

- `WIDE / MEDIUM / MCU / CU / ECU` 映射到 `wide / medium / medium_close / close / extreme_close`；
- `缓推 / 拉远 / 环绕 / 跟拍 / 固定 / 摇 / 升降` 映射到对应 movement；
- `过肩左/右` 映射到 `over_shoulder_l/r`；
- 表里没有目标对象，必须给 `--target-object` 或 `--target-point`；过肩行建议给 `--foreground-object`；
- `--to-table shots.json` 可反向生成分镜表，便于 review。

## 2. Shot list 格式

```json
{
  "schema_version": 1,
  "scene_id": "gas_station_noon",
  "fps": 24,
  "resolution": "1344x768",
  "defaults": {
    "target_object": "Hero",
    "lens_mm": 35,
    "subject_height": 1.7
  },
  "shots": [
    {
      "shot_id": "s01",
      "shot_size": "medium",
      "angle": "front",
      "movement": "static",
      "frames": 120
    },
    {
      "shot_id": "s02",
      "shot_size": "medium_close",
      "angle": "over_shoulder_r",
      "movement": "push_in",
      "duration_s": 5,
      "lens_mm": 50
    },
    {
      "shot_id": "s03",
      "shot_size": "wide",
      "angle": "high",
      "movement": "orbit",
      "frames": 120,
      "movement_amount": 0.8
    }
  ]
}
```

必填：`shot_id`，以及 `target_object` / `target_point` 二选一。
`defaults` 会被每个 shot 继承；shot 内同名字段覆盖默认。

### 2.1 景别

| `shot_size` | 画面纵向覆盖（主体高度的倍数） |
| --- | --- |
| `extreme_wide` | 8.0 |
| `wide` | 4.5 |
| `full` | 2.2 |
| `medium` | 1.5 |
| `medium_close` | 0.95 |
| `close` | 0.6 |
| `extreme_close` | 0.35 |

距离不是写死的米数，而是：

```
distance = subject_height × coverage ÷ (2 × tan(vertical_fov / 2))
vertical_fov = 2 × atan(sensor_height / (2 × lens_mm))
sensor_height = 36mm × resolution_h / resolution_w
```

所以同一景别在 35mm 和 50mm 下会自动换距离；主体高 1.7m 和 3.4m 也会自动翻倍。
`distance_m` 显式给出时优先，不再按景别计算。

### 2.2 角度

| `angle` | 方位 | 俯仰 |
| --- | --- | --- |
| `front` | 0° | +8° |
| `three_quarter` | +35° | +10° |
| `side` | +90° | +8° |
| `back` | 180° | +8° |
| `over_shoulder_l` | -50° | +12° |
| `over_shoulder_r` | +50° | +12° |
| `high` | +25° | +28° |
| `low` | +20° | -12° |
| `overhead` | 0° | +78° |
| `dutch` | +30° | +10°，roll 15° |

方位 0° = 相机在目标 `-Y` 一侧看向目标（适合面朝 `-Y` 的角色）；正值向 `+X` 旋转。
可用 `azimuth_deg` / `elevation_deg` / `roll_deg` 覆盖。

### 2.2.1 跟随目标

`follow_target: true` 让相机随 `target_object` 的平移量一起平移，保持相对构图：

```json
{"target_object": "Hero", "follow_target": true}
```

- 必须给 `target_object`，不能只给 `target_point`。
- 逐帧取对象包围盒中心；对象变换会跟随，骨骼变形不一定反映在 bbox，必要时先烘焙。
- 与 `foreground_object` 同用时，跟随的是前景角色（保持过肩关系）。

### 2.2.2 真过肩（OTS）

给 `foreground_object`，且 `angle` 为 `over_shoulder_l/r` 时，机位放到前景角色肩后，看向 `target_object`：

```json
{
  "angle": "over_shoulder_r",
  "foreground_object": "Hero",
  "target_object": "Opponent",
  "lens_mm": 35,
  "shoulder_back_m": 1.0,
  "shoulder_side_m": 1.0
}
```

- 默认 `shoulder_back_m = 0.65 × 前景高度`，`shoulder_side_m = 0.65 × 前景高度`。
- 会覆盖 `shot_size` 的距离计算；镜头、运镜、roll 仍按 spec。
- 推荐 28–35mm；50mm 容易把前景和对手都怼满。
- 不写 `foreground_object` 时，`over_shoulder_*` 仍是旧的“过肩角度”，不是真 OTS。

### 2.3 运镜

| `movement` | 效果 |
| --- | --- |
| `static` | 锁定机位 |
| `push_in` | 距离缩短 22% |
| `pull_out` | 距离增加 18% |
| `pan` | 方位 ±6° |
| `tilt` | 俯仰 ±7° |
| `truck` | 横向平移 ±0.225 × `movement_amount` 米 |
| `crane` | 高度 ±8°，距离 +8% |
| `orbit` | 绕主体 ±16° |
| `full_orbit` | 360° 环绕 |
| `handheld` | 小幅确定性漂移 |

`movement_amount`（默认 1.0）统一缩放幅度。

### 2.4 精确路径

需要复杂运镜时，用 `path` 覆盖预设运动：

```json
{
  "shot_id": "s04",
  "shot_size": "medium",
  "angle": "front",
  "movement": "static",
  "target_point": [0, 0, 1.2],
  "path": [
    {"t": 0.0, "position": [0, -5.0, 2.0], "target": [0, 0, 1.2]},
    {"t": 0.5, "position": [3.0, -2.0, 2.2], "target": [0, 0, 1.2]},
    {"t": 1.0, "position": [4.0, 1.5, 1.8], "target": [0, 0, 1.2]}
  ]
}
```

路径点按 `t` 非递减排列；位置和注视点都做 smoothstep 插值。

---

## 3. 目标绑定与主体高度

- `target_object`：用对象世界空间包围盒中心作为注视点；对象高度自动作为 `subject_height`（除非显式给了 `subject_height`）。
- `target_point`：直接给世界坐标，优先于对象包围盒。
- `target_object` 的绑定在渲染前解析一次；动画目标请先冻结/烘焙，或改用逐帧 `path`。

如果场景里没有明确的主体对象，用 `target_point` + `subject_height` 即可。

---

## 4. 输出布局

```
<outdir>/
  previz_manifest.json
  multicam_grid.jpg    # 每镜中间帧拼成的 3 列总览
  s01/
    frames/frame_0000.png ...
    master.mp4
    proxy.mp4          # 12 fps / 864×480 / SAR 1:1
    contact.jpg        # 默认 5 格
  s02/...
```

`multicam_grid.jpg` 是整场 previz 的一眼验收图；镜头多时按 3 列换行，空位用黑底补齐。`--no-grid` 可关闭。

### 4.1 一帧预览

```bash
blender -b scene.blend --python whitemodel_multicam.py --   --shots shots.json --outdir D:/work/preview --preview
```

每镜只渲染中间帧（或 `--preview-frame` 指定帧），输出：

```
D:/work/preview/
  a_medium/preview.png
  a_close/preview.png
  a_wide/preview.png
  multicam_preview.jpg
```

确认构图后再去掉 `--preview` 全量渲染。预览不生成 manifest，也不编码。

`master.mp4` 用 `--res` / `--fps`（或 shot 内设置）编码；`proxy.mp4` 固定 12 fps / 864×480 / SAR 1:1，直接给 H3 Ref2VA 用。

### 4.1 `previz_manifest.json`

每个 shot 包含：

- `shot_id` / `rig_id` / `frames` / `fps` / `resolution` / `duration_s`
- `spec`：景别、角度、运镜、焦段、roll、subject
- `camera`：方位、俯仰、距离、镜头、FOV、目标对象/点、路径、主体高度
- `samples`：0 / 25 / 50 / 75 / 100% 的机位位置与注视点
- 顶层 `grid`：总览图路径（若生成）
- `outputs`：`master` / `proxy` / `contact_sheet` 的路径、SHA-256、ffprobe 信息

下游用 manifest 直接找文件，不再人工拼路径。

---

## 5. CLI 参考

### `shot_spec.py`

```bash
python shot_spec.py --check shots.json          # 校验，输出 OK / 错误
python shot_spec.py --print-prompt shots.json   # 每个 shot 的提示词片段
python shot_spec.py --json shots.json           # 解析后的完整机位计划
python shot_spec.py --json shots.json --shot s02
python shot_spec.py --example                   # 示例 shot list
```

### `whitemodel_multicam.py`

| 参数 | 作用 |
| --- | --- |
| `--shots` | 必填，shot list JSON |
| `--outdir` | 必填，输出根目录 |
| `--res` / `--fps` | 覆盖默认分辨率 / 帧率 |
| `--frames` | 覆盖所有 shot 的帧数（快速预览） |
| `--only s01,s03` | 只渲染指定 shot |
| `--dry-run` | 只打印解析后的机位和提示词，不渲染 |
| `--frames-only` | 只出 PNG 序列，不编码、不生成 manifest |
| `--no-proxy` / `--no-contact` / `--no-encode` | 跳过对应产物 |
| `--no-grid` | 不生成 `multicam_grid.jpg` 总览 |
| `--preview` | 每镜只渲 1 帧，出 `multicam_preview.jpg`，不编码/不写 manifest |
| `--preview-frame N` | 预览帧号，默认中间帧 |
| `--engine workbench\|scene` | 默认 Workbench；`scene` 保留 .blend 的渲染设置 |
| `--shading MATERIAL\|SINGLE` | Workbench 着色 |
| `--save-blend` | 保存带多机位和关键帧的 .blend |
| `--ffmpeg` / `--ffprobe` | 显式工具路径 |

### `previz_manifest.py`

```bash
python previz_manifest.py --verify previz_manifest.json
python previz_manifest.py --verify previz_manifest.json --json
python previz_manifest.py --verify previz_manifest.json --no-probe   # 只查存在/SHA
```

---

## 6. 常见问题

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| 中景人物撑满画框 | 用了旧版固定米数 | 现在按主体高度/镜头视场算；给对 `subject_height` 或 `target_object` |
| 所有机位看起来一样 | shot 没写 `shot_size`/`angle`，全落默认 | 每个 shot 明确写景别、角度、运镜 |
| 过肩镜头不像过肩 | `over_shoulder_*` 只是角度，不是双人 OTS | 用 `target_point`/`path` 精确摆位，或等后续前景角色绑定 |
| 动画主体对不上 | 目标在渲染前只解析一次 | 冻结/烘焙目标，或用逐帧 `path` |
| ffmpeg 找不到帧 | `--outdir` 是相对路径，Blender 解析基准不同 | 用绝对路径；脚本已对 outdir 做 `resolve()` |
| manifest 验证失败 | 代理规格/帧数/SHA 不符 | 看 `--json` 的 `errors`；用 `--no-probe` 区分文件问题和媒体问题 |

---

## 7. 接 H3

manifest 里的 `outputs.proxy` 可以直接作为 Ref2VA 的视频参考，不用手工拼路径：

```bash
python skills/h3-generate/scripts/h3_generate.py   --workflow-template h3_c_ref2va768   --prompt-file prompts/shot05.txt   --previz-manifest D:/work/multicam/previz_manifest.json --previz-shot s02   --ref-image face.png --ref-image body.png   --component-set auto --watch
```

- `--previz-manifest` 与 `--ref-video` 互斥。
- 多 shot manifest 必须给 `--previz-shot`；单 shot 可省略。
- 优先取 `proxy`，没有才回退 `master`；manifest 有 `sha256` 时会先校验。

---

### 7.1 写进 show.json

多镜项目不必每镜写 `white_model.proxy`：

```json
{
  "previz_manifest": "refs/previz_manifest.json",
  "shots": [{
    "id": "s02",
    "previz_shot": "s02",
    "white_model": {"source": "refs/wm_s02_master.mp4", "version": "wm_v3"}
  }]
}
```

showrunner 会解析 manifest、校验 SHA，并把 `--previz-manifest/--previz-shot` 传给 `h3_generate`。

## 8. 版本 diff

白模改版后，用 `previz_diff.py` 判断哪些镜头必须重跑 H3：

```bash
python scripts/previz_diff.py --old v1/previz_manifest.json --new v2/previz_manifest.json
python scripts/previz_diff.py --old v1/previz_manifest.json --new v2/previz_manifest.json --json
python scripts/previz_diff.py --old v1/previz_manifest.json --new v2/previz_manifest.json --fail-on-change
```

比较项：

- 机位、注视点轨迹的最大位移；
- 镜头、FOV、roll、距离、方位、俯仰；
- `frames` / `fps` / `resolution`；
- `spec`（景别/角度/运镜）；
- 代理 SHA-256。

`--fail-on-change` 有变化时退出 2，可放进 CI 或批处理门禁。只改提示词、不改白模机位的镜头不需要重跑。

---

## 9. 边界

- 这是 previz 机位层，不是完整镜头编辑器；复杂调度用 `path`。
- 不支持自动双人过肩、镜头间切换、对白口型；这些交给 `h3-director` / 提示词。
- 目标高度取世界包围盒，旋转过的对象也按世界 Z 计算；极端姿势可能偏高，必要时显式给 `subject_height`。
- 每个 shot 独立相机；同一场景多机位是“分别渲染”，不是一次渲染内切换。
