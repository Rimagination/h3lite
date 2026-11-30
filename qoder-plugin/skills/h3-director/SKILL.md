---
name: h3-director
description: 设计多镜短剧、动作/战斗场面与分镜；规划镜头时长、景别、场面覆盖、首尾帧链、角色连续性、H3 原生台词与声音圣经（选角声学距离、每镜声音验收）。当用户要做短剧、多镜头故事、打斗、分镜表、场面调度、连续角色视频，或要求人物声音/音色跨镜一致时使用。
---

# 分镜导演：从故事到可生成的镜头表

输出物：分镜表 + 构图关键帧计划 + 每镜的提示词任务与生成参数。**本 skill 只设计，不提交生成**；渲染交给 `h3-generate`，剪辑交给 `h3-post`。动作戏先读 [`references/action-combat.md`](references/action-combat.md)，不要套文戏的默认节奏。

## 单次生成可以多镜

H3 的官方提示词支持在一条时间线内写切点；本机 Set C FL2VA 已实测：一条约 10 秒的提示词写入 4 个 `[Shot]`，输出在 2.42 s、5.04 s 出现硬切，末尾落到尾帧。不要沿用“一次生成只能是一个连续镜头”的旧限制。

- 约 10 秒优先用 **FL2VA 一条生成 3–4 拍**：身份、服装、色板、灯光、雨/雾和底噪天然连续，比逐镜生成再拼更不容易割裂。这条默认针对**文戏/叙事**。
- **密集打斗不套这条默认**：动作戏先按 `action-combat.md` 数动作事件。5 秒 5–7 个事件是默认单元；10 秒只有 9–13 个事件才值得单条，否则拆 2 × 5 秒链式。3 秒只够一次冲击/插入，不够一套交手。
- 切点是导演目标，不是合同。模型可能把相邻两拍合并成一次转身、推近或摇镜；只要仍有 3–4 个清楚的视觉段，切点落在动作/视线转移上，就接受，不因少一个硬切重跑。
- 需要更明确的硬切时，每个切点单独写 `This is a hard cut.`，切后重述景别、机位、朝向和道具状态；验收按实际视觉段数，不按提示词里的 Shot 数。
- 超过 4 拍、总长超过约 15 秒、动作密度不足、单镜台词太长，或同一条提示词连续两次都形成不了新构图，才拆成多条生成。拆后按 `h3-post` 的连续性与整条 loudnorm 规则处理。

## 本机节奏约定

这些是本项目验证过的默认值，不是模型限制；用户明确要求时以当次为准。

- **文戏快节奏短剧约 3 秒一镜**：`--length 72` 实际输出 73 帧 ≈ 3.042 s。不要为凑 3.000 s 硬裁；保留自然帧数，切点落在动作或自然边界上。动作戏不要按 3 秒一拳拆，见下一条。
- **常规叙事 5 秒一镜**：`--length 124` 实际 ≈ 5.167 s。
- **动作戏默认 5 秒一个生成单元**：`--length 124`，5–7 个主要动作事件、1–3 个视觉段。3 秒只用于单次冲击/插入；10 秒需要 9–13 个事件；15 秒需要 13–18 个事件，通常不如拆 3 × 5 秒。事件不够时 H3 会用慢放、停顿和空时间填满。
- **单段上限 362 帧**（约 15 s @ 24 fps）。超过就链式拆段；**不要提交 481 帧**——本机曾出现 48 W 自旋死锁，必须重启服务。362 帧竖屏单段实测约 12 分钟。
- 3 秒文戏的预算是：一个动作落地 + 一个运镜 + 一句短语（约 6–10 词）。5 秒文戏可以加 1–2 个次级动作和 12–16 词台词。动作戏按事件数算，不按台词长度算。
- 短剧默认 9:16 竖屏（768×1344 或 1024×1344 一类合法画布）；快速动作与全身构图容易比例失真，优先**腰上/3/4 身中景**，保持 7.5 头身；必须全身时减小跳跃幅度，或改用 1344×768 横屏。
- 先写分镜表，再写动作因果链，再画**构图**关键帧（动作戏只锁首/尾，不画动作相位序列），最后才写提示词。动作戏用多张关键帧去插值连续打斗已被本机 E1 证伪：Add Guide 会钉帧并产生硬切/定格。

## 分镜表字段

| # | 秒 | 景别 | 摄影机 | 动作（含完成态） | 台词/声音 | 首帧 | 尾帧 | 路线 |
|---|---|---|---|---|---|---|---|---|
| 1 | 3.0 | WIDE | 缓推 | 她停步，手完全攥紧硬币 | 雨声；无台词 | K1 | K2 | FL2VA |

动作戏在“动作”列按 `A1 / B1 / A2...` 标事件并数总数，不要只写“两人打斗”；5 秒单元少于 5 个主要事件就重编。

补充规则：

- 每镜只写**一个主运镜**；复合运动分时段。
- 备注写镜头目的、入/出画方向、视线方向；不要只写景别。
- 文戏每镜动作写到完成态（“刀已完全入鞘并停住”）；动作戏写到命中结果、位移或新劣势，不要回到起手式。
- 相邻镜头景别交替（WIDE → CU → MEDIUM），不要连续同景别同机位。
- 切点优先落在动作中段或视线转移上；整片至少有一次景别/机位变化来标记节奏。
- 10 秒可用 3–4 拍一条生成（hook → build/turn → payoff），这是文戏默认；动作戏先数 9–13 个主要动作事件，不够就拆 2 × 5 秒。15 秒以上再考虑 4–5 拍或链式分段。

## 分镜表 ↔ ShotSpec

上面的 9 列表可以直接转成白模多机位 shot list：

```bash
python scripts/shot_table.py --from-table storyboard.md --target-object Opponent --foreground-object Hero --out shots.json
python scripts/shot_table.py --to-table shots.json
```

- `--from-table`：景别 → `shot_size`，摄影机 → `angle` / `movement`，秒 → 时长；表里没有目标对象，必须给 `--target-object` 或 `--target-point`。
- `--to-table`：从 shot list 反向生成分镜表，便于 review。
- 映射：WIDE→wide、MEDIUM→medium、MCU→medium_close、CU→close、ECU→extreme_close；缓推→push_in、环绕→orbit、跟拍→follow、固定→static；过肩左/右→over_shoulder_l/r。
- 过肩行建议同时给 `--foreground-object <近景角色>`，否则只会生成过肩角度，不会是真 OTS。
- 未知景别回退 medium 并给出 warning；`--strict` 把 warning 判失败。

## 专业覆盖与调度

先写一句场景：谁想要什么、什么挡住他、他做了什么、局面变成什么。答不出来，加机位也救不了。每个 beat 只回答一个问题，带来一个新信息。

- 覆盖按目的分：建立空间、施压/权力、反应/决定、关键信息、转场。文戏 10 秒 3–4 拍最多选 3–4 个目的，不做“同一瞬间的五个角度”；动作戏按攻防信息切，不按情绪目的凑拍。
- 文戏的经典 master shot + coverage 在 H3 里压成一条 3–4 拍；超过 4 拍、超过约 15 秒或需要两套地点/参考时才拆条。动作戏按 5 秒攻防单元和因果链接，不按文戏 coverage 凑拍。
- 轴线：两人/人与物之间保持同一侧；A 看画右，B 就看画左；车辆和行走保持屏幕方向。过线用中性镜头或可见运镜，不在两个静态机位之间跳边。
- 30°：切后角度至少变约 30°，或景别有实质变化；同景别、同侧、同机位就是跳剪。
- 视线/动作：eyeline 要对上；动作切在中段，下一镜接同一相位；记录出画侧、持物手、门/灯状态。
- Blocking 写位置、距离、朝向和遮挡：前/中/后景分层；用高度、距离、门框制造权力关系；一个 beat 只变一次走位。
- 预算：文戏每拍 1 个强动作、1 个主运镜、1 句台词；一条不超过 3 个重要角色、1 个地点、1 个特殊物理。动作戏把“一个强动作”理解为一条因果链里的 1–2 招，5 秒整条 5–7 个主要动作事件；不要一拳一镜，也不要一场戏塞十个事件。超了就拆或简化。
- 节奏：文戏 3–5 秒一切；动作戏默认 5 秒一个生成单元，段内 1–3 个视觉段。允许 6–8 秒 hero hold，但打斗里不要用对峙和定格充当 hero hold；不要连续三个同景别/同机位/同运镜。
- 动作戏不是禁区：真正有效的是具体招式、受力方向、命中反馈和连续因果链，而不是 `two people fighting`。精确手指细活、兵器缠绕、多人同时接触仍要拆/简化；完整方法见 [`references/action-combat.md`](references/action-combat.md)。
- 一个镜头只完成一次转化：文戏从站到坐、从怀疑到决定；动作戏从交手前状态到一个新的攻防位置。每次生成当交付，不设计必须靠后期修补的镜头。

完整判断、覆盖表和连续性清单见 `references/professional-coverage.md`。

## 连续性与锚点

多镜或身份敏感时，先写内部锚点表（不展示给用户也可）：

```text
Subject A: 黑发、深灰风衣、右眉疤
VOICE A (S1): 日语、F0 约 100 Hz、干涩沙哑、语速慢、句尾下沉、近麦
Picture 1: 主两针关键帧
Picture 2: 反向关键帧，同海岸、同服装、同天气
Audio 1: voice_A_dry.wav（单人干声 5–8 s，只作音色参考，不复制其台词）
Retention: 脸、发型、服装、体型比例、地点色板、音色与语速
Allowed change: 视线、手部小幅动作、机位、海水运动
Forbidden drift: 换装、年龄变化、多出人物、天气改变、音色变年轻/变亮
```

- 人物外貌描述在每镜**逐字一致**（发色、瞳色、服装、体型），不要换同义词、不要加新配饰。**VOICE 块同样逐字一致**，且与外貌块分开。
- 同场两个同性别说话人的 F0 目标带差 ≥25–30 Hz（约 4 个半音）且质地不同；一条里 ≤2 个说话人。底床声指定唯一正典来源。
- 每镜写 `Visible actors in this shot: ...` 与 `Do not swap, duplicate, or add cast members.`，防止背景多出一个人。
- 一镜的角色用稳定名字（`Man A`、`Subject A`），不要起别名后中途改口。
- 首尾帧链：上一镜真实尾帧可以直接作为下一镜首帧；若动作要跨镜连续，**切在动作中段**，不要切在收势。
- 遮挡镜头（过肩、背影）的第一帧必须仍能看到被遮者的肤色、发型、服装线索；纯文字锁身份不够，关键帧要用参考图继承。人物被肩膀完全挡住时，H3 会发明一个新身份。
- 每镜在提示词里写“哪些必须保留、哪些允许变化、哪些禁止漂移”，与锚点表一致。

## 台词纪律

- **台词必须进 H3 原生整体生成**，不做后期 TTS 拼接（本项目硬规则）。后期只做响度、字幕、混音。
- **先定声音圣经再写分镜**：每个角色一行（语言 / F0 目标带 / 质地 / 语速 / 咬字 / 情绪基线 / 正典样本），全片逐字复用。底床声（念经、雨、嗡鸣）也要指定唯一正典来源，不要每镜各自生成。完整方法见 [`../h3-prompt/references/voice-consistency.md`](../h3-prompt/references/voice-consistency.md)。
- **选角就要拉开声学距离**：同场两个同性别说话人 F0 目标带差 ≥25–30 Hz（约 4 个半音）且质地不同；一条里 ≤2 个说话人最稳，3 个以上同性别说话人默认高风险。模型靠音高/共振峰区分说话人，不靠提示词绑定；距离不够时改设定或拆条，不要指望形容词。
- 一次生成 ≤362 帧；长台词拆成同说话人的链式段，每段沿用同一角色参考和同一声音描述。不要在同一条里塞多句长台词——单镜多句会压缩、漂移、提前说完。
- 台词预算约 0.36 s/词（经验值），一条 ≤6 个对白轮次；超了就拆条。
- 每镜一句为主；说话者写 `says the line once and nothing else: "<原语言台词>"`。
- 画面里有第二张脸，就给它正向静止事实：`lips at rest, jaw closed, breath lifting the chest`。否则容易出现含糊 fill-babble 或台词重复。
- 轻笑、叹气、"嗯"这类 incidental 发声要么写成正式台词，要么删掉；裸写会被当成台词并打乱说话人路由。
- 台词短时不要留空白窗口：扩写到约 8 词以上，或写明环境音/动作事件占满剩余时间；也可以把镜头剪短到台词长度。
- 语言保持用户原文（日语/中文），周围描述用英文；不翻译台词。
- 生成后必须**听**并核对实际说出的词，音频流存在不等于台词正确；跨镜音色另按 `h3-post` 的声音一致性审计量化验收。

## 路线选择

| 目标 | 路线 |
|---|---|
| 单镜、有明确首帧、要精确开场构图 | `I2VA`（`h3_c_i2va768`） |
| 约 10 秒 3–4 拍、首尾构图都要锁（文戏默认） | `FL2VA` 单条多镜（`h3_c_fl2va768`） |
| 5 秒动作单元、首帧动作已上膛/尾帧动作中段 | `I2VA`（`h3_c_i2va768`）或 `FL2VA` 首尾两帧 |
| 人像/角色成片、身份一致性优先 | `Ref2VA`（`h3_c_ref2va768`，`ref_image_size=match`） |
| 跨镜音色一致优先、且有干净干声样本 | `Ref2VA` + `--ref-audio`（音色参考；I2VA/FL2VA 无音频输入） |
| 纯环境/物体/风格测试 | `T2VA` |

人像默认 `Ref2VA`：脸更大更清晰、身份更稳；需要严格运镜或末帧锚定时改 `FL2VA`。两者耗时接近（1344×768、124 帧约 152 s vs 161 s）。8 GB 机器不要把人像低分辨率 T2VA 当最终质量路线。动作戏不要为了锁动作相位而生成多张 Add Guide 关键帧；路线与兼容性见 `action-combat.md`。

## 关键帧

- 每个需要首帧的镜头单独生成一张，文件名互不相同；并行调用时提示词开头也要不同，避免同名覆盖。
- 图像工具会在底部加“AI 生成”水印条，喂给 H3 前裁掉：`ffmpeg -i in.png -vf "crop=iw:ih-80:0:0" -pix_fmt rgb24 out.png`。
- 遮挡/反打镜头用清晰的双人帧作参考图继承身份（`input_fidelity` 约 0.7–0.9），不要只靠文字。
- 关键帧是锚点不是第二段故事：服装、光位、天气、背景先与主参考一致，再谈动作。
- 生成顺序：先出主关键帧并确认角色，再派生尾帧与反打帧；不要批量画完再发现角色不对。
- **动作戏只画构图关键帧**：首帧（动作已上膛）或首 + 尾两帧。不要画 3–6 张动作相位图塞进 Add Guide；本机 E1 已证明它会钉帧并产生硬切/定格，不是连续动作插值。需要多关键帧时，明确把它当动态分镜/允许硬切的板子。
- 连续打斗用真实尾帧链式时，切在动作中段；尾帧选命中后位移或追击起点，不选收势。身份块在下一段逐字复制。

## 交接

本 skill 只做分镜与关键帧，不直接跑渲染。`references/` 里出现的 `scripts/h3_fastpath.py`、`h3_generate.py` 等命令均属于 `h3-generate` skill 的 `scripts/`。

- 分镜定稿后落成 `show.json` 的 `shots[]`：每镜 ID、prompt、mode、template、length、seed、参考图/音频、首尾帧、白模版本和 `acceptance`；先过 `h3-generate/scripts/h3_show_validate.py`，再写提示词/提交。合同见 [`../h3-generate/references/show-contract.md`](../h3-generate/references/show-contract.md)。
- 每镜交给 `h3-prompt`：模式、字段、身份块、**VOICE 块**、动作完成态、台词与声音；动作戏附因果链和事件数。
- 生成参数交给 `h3-generate`：模板、分辨率、帧数、首/尾帧/参考图路径、seed；动作戏先走 5 秒提示词基线，再按阶梯加辅助 LoRA。
- 剪辑点交给 `h3-post`：单次多镜只核对请求切点与视觉段，不做逐镜 loudnorm；逐镜拼接才走拼接流程。
- 任何一镜的验收条件（身份、动作落地、台词可听清、动作事件数、是否近静止）写进分镜表备注，不要只留在对话里。

## 资源

- `references/action-combat.md`：动作密度、因果链、实时速度、首尾帧、慢放诊断、动作 LoRA 兼容性与测试阶梯。
- `references/professional-coverage.md`：场景目标/障碍/转折、覆盖目的、180°/30°、blocking、复杂度与节奏预算、出入画连续性。
- `references/shot-timing.md`：3/5/15 秒节奏、帧数与切点、构图与比例。
- `references/native-dialogue.md`：H3 原生台词、链式分段、嘴部静止、验证。
- [`../h3-prompt/references/voice-consistency.md`](../h3-prompt/references/voice-consistency.md)：声音圣经、选角声学距离、参考音频绑定与已知坑、跨镜音色验收门限。
- `references/director-sequences.md`：单条多镜与多段链式的取舍、关键帧继承、拼接连续性。
- `references/agent-workflow.md`：意图路由、锚点卡、五遍增强。
- `references/face-quality.md`：人像路线 A/B 与护栏。
- [`../h3-generate/references/show-contract.md`](../h3-generate/references/show-contract.md)：开拍前合同与 `show.json` 镜头卡字段。
- `scripts/shot_table.py`：分镜表 ↔ ShotSpec shot list 双向转换，含景别/运镜/角度映射。

## 来源

- 官方 H3 仓库：https://github.com/MiniMax-AI/MiniMax-H3
- StudioBinder, 180-degree rule: https://www.studiobinder.com/blog/what-is-the-180-degree-rule/
- StudioBinder, film blocking: https://www.studiobinder.com/filmmaking-techniques-film-blocking/
- OSideMedia, higgsfield-ai-prompt-skill: https://github.com/OSideMedia/higgsfield-ai-prompt-skill
- 公开多镜与连续性写法参考（非运行时依赖）：https://github.com/higgsfield-ai/skills
- Wushu Action v7：https://huggingface.co/Jojocodex/wushu-action-v7-minimax-h3-fl2va-ref2va-lora
- Combat Base V2：https://huggingface.co/JOKER141/MiniMax-H3-Combat-Base-V2
- General Motion Continuity Repair：https://huggingface.co/JOKER141/MiniMax-H3-General-Motion-Continuity-Repair
- PDD Acc LoRA：https://huggingface.co/alibaba-pai/MiniMax-H3-Acc-LoRAs
