const $ = (id) => document.getElementById(id);

const state = {
  projects: [],
  project: null,
  show: null,
  shot: null,
  promptRel: null,
  promptAbs: null,
  jobId: null,
  currentJob: null,
  polling: false,
  pollFailures: 0,
  jobs: [],
  filter: "all",
  search: "",
  theme: localStorage.getItem("h3-studio-theme") || "dark",
  lang: localStorage.getItem("h3-studio-lang") === "en" ? "en" : "zh",
  rail: localStorage.getItem("h3-studio-rail") === "collapsed" ? "collapsed" : "expanded",
  view: localStorage.getItem("h3-studio-view") === "shots" ? "shots" : "project",
  projectView: null,
  projectProgress: null,
  progressShow: null,
  progressTimer: null,
  progressLoading: false,
  progressDone: -1,
  assetFilter: "all",
  assetId: null,
  saveState: { key: "prompt.loaded", time: null },
  assistantMessages: [],
  assistantBusy: false,
  assistantConfig: null,
  assistantSettings: false,
  renameJobId: null,
  takeSelection: new Set(),
  queueOpen: false,
  queueTimer: null,
  queueData: null,
  deleteTakeId: null,
  deleteTakeShot: null,
};

const I18N = {
  zh: {
    "brand.sub": "本地视频工作台",
    "top.search": "搜索项目或镜头…",
    "top.theme": "切换主题",
    "top.local": "本地",
    "queue.open": "任务队列",
    "queue.eyebrow": "本地执行",
    "queue.title": "任务队列",
    "queue.active": "运行中",
    "queue.failed": "失败 / 中断",
    "queue.done": "最近完成",
    "queue.noActive": "当前没有运行中的任务",
    "queue.noFailed": "没有失败任务",
    "queue.noDone": "还没有完成任务",
    "queue.comfy": "ComfyUI · 运行 {running} / 排队 {pending}",
    "queue.guardOn": "队列守卫开启：同一时间只跑一条",
    "queue.guardOff": "队列守卫关闭",
    "queue.cancel": "取消",
    "queue.retryFast": "用 fast 重试",
    "queue.openProject": "打开",
    "queue.unknownProject": "未知项目",
    "queue.profile": "profile {profile}",
    "queue.elapsed": "{time}",
    "rail.expand": "展开侧边栏",
    "rail.collapse": "收起侧边栏",
    "rail.projects": "项目",
    "rail.new": "新建项目",
    "rail.jobs": "最近任务",
    "rail.language": "语言",
    "rail.server": "ComfyUI · 本地",
    "rail.hint": "提示词 → 提交 → 预览。节点图留在后台。",
    "rail.emptyProjects": "没有匹配的项目",
    "rail.emptyJobs": "还没有任务",
    "board.crumb": "项目",
    "board.selectProject": "选择一个项目",
    "board.selectHint": "从左侧项目开始，或新建一个。",
    "board.refresh": "刷新",
    "board.agent": "Agent",
    "board.contract": "选择合同",
    "board.noShots": "还没有镜头",
    "board.noShotsHint": "选择一个带 show 合同的项目，或从模板新建。",
    "board.noMatch": "没有匹配的镜头",
    "board.noMatchHint": "换个筛选，或清除搜索。",
    "filter.all": "全部",
    "filter.t2v": "T2V",
    "filter.ref2va": "Ref2VA",
    "filter.pending": "待跑",
    "filter.done": "已完成",
    "filter.failed": "失败",
    "inspector.emptyTitle": "选择一个镜头",
    "inspector.emptyHint": "编辑提示词、查看参考与 previz，然后一键提交。",
    "tabs.prompt": "提示词",
    "tabs.assets": "资产",
    "tabs.job": "任务",
    "prompt.placeholder": "选择一个镜头后加载提示词…",
    "prompt.save": "保存提示词",
    "prompt.loaded": "已加载",
    "prompt.dirty": "未保存",
    "prompt.saved": "已保存",
    "prompt.chars": "{n} 字符",
    "prompt.noFile": "没有加载提示词文件",
    "assets.refs": "参考图",
    "assets.previzContact": "previz 接触表",
    "assets.previzVideo": "previz 视频",
    "assets.empty": "这个镜头没有参考图或 previz 资产。",
    "settings.route": "路线",
    "settings.aspect": "画幅",
    "settings.frames": "请求帧数",
    "settings.seed": "seed",
    "settings.refs": "参考图",
    "settings.previz": "previz",
    "settings.prompt": "提示词",
    "settings.apply": "应用参数",
    "settings.saved": "参数已更新",
    "settings.steps": "采样步数",
    "settings.stepsDefault": "默认",
    "settings.steps4": "4 步",
    "settings.steps6": "6 步",
    "settings.steps8": "8 步",
    "settings.stepsCustom": "自定义",
    "settings.stepsHint": "4 步快、6 步标准、8 步高；也可以直接输入步数。",
    "settings.resolutionCustom": "自定义…",
    "settings.resolutionPlaceholder": "宽x高，如 1920x1080",
    "settings.badResolution": "画幅格式应为 1920x1080",
    "settings.badSteps": "步数需在 1-200 之间",
    "settings.framesHint": "5s≈124 · 10s≈244 · 15s≈362；可直接输入",
    "settings.badFrames": "帧数需在 1-1000 之间",
    "settings.badTemplate": "模板不能为空",
    "settings.randomSeed": "随机",
    "settings.chooseRefs": "选择",
    "settings.seedKeep": "留空保持不变",
    "settings.fps": "fps",
    "settings.optional": "可选",
    "job.run": "一键提交",
    "job.rerun": "重新生成",
    "job.rerunTitle": "换一个 seed，再生成一条",
    "job.rerunStarted": "已换 seed：{seed}，正在生成新的一条",
    "job.rerunBusy": "当前这一条还在生成，等结束再抽",
    "job.cancel": "取消任务",
    "job.cancelling": "正在取消…",
    "job.cancelled": "任务已取消",
    "job.retryFast": "用 fast 重试",
    "job.retryStarted": "已用 fast 重新提交",
    "job.cancelHint": "取消会中断 ComfyUI 里正在跑的这一条。",
    "job.restartRecovered": "工作台恢复了一个中断的任务，状态已更新。",
    "job.newTakeReady": "新 Take 已生成，旧 Take 保留",
    "take.title": "Take 条",
    "take.count": "{n} 条",
    "take.compare": "对比已选",
    "take.compareShort": "对比",
    "take.compareTitle": "并排比较 Take",
    "take.compareHint": "选 2～4 条并排播放；采用状态只改显示，不删其他 Take。",
    "take.accept": "采用",
    "take.accepted": "已采用",
    "take.unaccept": "取消采用",
    "take.rerun": "基于此再抽",
    "take.empty": "还没有成功产出的 Take。",
    "take.index": "Take {n}",
    "take.selected": "已选 {n}/4",
    "take.needTwo": "至少选 2 条 Take",
    "take.tooMany": "最多选 4 条",
    "take.acceptedToast": "已采用这条 Take",
    "take.unacceptedToast": "已取消采用",
    "take.rerunStarted": "已基于这条 Take 重新提交",
    "take.countBadge": "{n} Take",
    "take.chain": "接下一镜",
    "take.chainStarted": "已创建 {shot}，检查提示词后提交",
    "take.chainBusy": "正在从上一镜提取最后 20 帧…",
    "take.delete": "删除",
    "take.deleteTitle": "删除 Take",
    "take.deleteHint": "删除后这条 Take 不再出现在列表；不会影响其他 Take。",
    "take.deleteFile": "同时删除成片和接触表文件（不可恢复）",
    "take.deleteConfirm": "删除",
    "take.deleted": "Take 已删除",
    "job.nameLabel": "任务名",
    "job.rename": "重命名",
    "job.renameTitle": "重命名任务",
    "job.renameHint": "只改最近任务里显示的名称，不影响项目、镜头和生成结果。",
    "job.namePlaceholder": "例如：硬汉近景 take 2",
    "job.renameSave": "保存",
    "job.renamed": "任务名已更新",
    "job.nameEmptyHint": "留空恢复默认名",
    "job.renameTooltip": "重命名任务",
    "job.idle": "空闲",
    "job.previewEmpty": "提交后在这里看出片。",
    "job.previewLabel": "成片预览",
    "job.statusLabel": "任务状态",
    "shot.settingsLabel": "生成参数",
    "job.download": "下载视频",
    "job.elapsed": "{n} 秒",
    "job.noPrompt": "无提示词",
    "job.generating": "生成中 · 已用 {time}",
    "job.eta": "预计还剩 {n}",
    "job.almostDone": "即将完成",
    "job.queuedWait": "等待 ComfyUI 空闲",
    "job.doneAt": "完成 · 用时 {time}",
    "progress.title": "生成进度",
    "progress.shotsDone": "{done}/{total} 镜完成",
    "progress.allDone": "全部完成",
    "progress.running": "正在生成 {shot}",
    "progress.queued": "等待生成 {shot}",
    "progress.failedCount": "{n} 镜失败",
    "progress.eta": "约剩 {n}",
    "progress.elapsed": "已用 {time}",
    "time.minutesShort": "{n} 分钟",
    "status.idle": "待跑",
    "status.queued": "排队",
    "status.running": "生成中",
    "status.submitting": "提交中",
    "status.success": "完成",
    "status.failed": "失败",
    "status.cancelled": "已取消",
    "status.interrupted": "已中断",
    "status.verificationFailed": "验收失败",
    "newProject.title": "新建项目草稿",
    "newProject.hint": "先描述你想拍什么；创建后可以修改提示词和镜头参数，再点提交。",
    "newProject.name": "项目名",
    "newProject.namePlaceholder": "例如：雨夜外卖员",
    "newProject.description": "项目简介（可选）",
    "newProject.descriptionPlaceholder": "用一两句话介绍这个项目…",
    "newProject.idea": "你想拍什么",
    "newProject.ideaPlaceholder": "例如：成年男性外卖员，雨夜，霓虹巷口；他停下电动车，抬头看向楼上的一盏暖灯。",
    "newProject.refs": "参考图（可选）",
    "newProject.previz": "白模 / previz（可选）",
    "upload.refs": "上传参考图",
    "upload.previz": "上传白模视频",
    "upload.manifest": "上传 previz manifest",
    "upload.dropHint": "也可以把图片 / 白模视频 / JSON 拖到这里",
    "upload.uploading": "上传中… {name}",
    "upload.done": "已上传 {name}",
    "upload.failed": "上传失败：{msg}",
    "upload.needProject": "先选择一个项目",
    "upload.needShot": "先选择一个镜头",
    "upload.attached": "已加入当前镜头",
    "newProject.createDraft": "创建草稿",
    "project.draft": "草稿",
    "shot.edit": "编辑镜头",
    "shot.editTitle": "编辑镜头参数",
    "shot.mode": "路线",
    "shot.resolution": "画幅",
    "shot.frames": "请求帧数",
    "shot.template": "模板",
    "shot.profile": "profile",
    "shot.profileDefault": "默认（4 步）",
    "shot.profileFast": "fast · 4 步",
    "shot.profileBalanced": "balanced · 6 步",
    "shot.profileQuality": "quality · 8 步",
    "shot.refs": "参考图",
    "shot.refsHint": "勾选要用的参考图，然后点「保存镜头参数」生效。",
    "shot.save": "保存镜头参数",
    "shot.saved": "镜头参数已保存",
    "shot.play": "播放出片",
    "shot.noRefs": "项目里还没有参考图；可以先创建 T2V 草稿。",
    "assistant.open": "AI 助理",
    "assistant.title": "AI 助理",
    "assistant.eyebrow": "工作台内置",
    "assistant.settings": "模型设置",
    "assistant.newChat": "新对话",
    "assistant.notConfigured": "未配置",
    "assistant.configured": "已配置 · {model}",
    "assistant.preset": "常见服务",
    "assistant.presetCustom": "自定义 / 选择常见服务",
    "assistant.baseUrl": "Base URL",
    "assistant.apiKey": "API Key",
    "assistant.model": "模型",
    "assistant.temperature": "Temperature",
    "assistant.maxTokens": "Max tokens",
    "assistant.save": "保存设置",
    "assistant.test": "测试连接",
    "assistant.testing": "测试中…",
    "assistant.testOk": "连接成功：{model} · {ms} ms",
    "assistant.testSaveHint": "点「保存设置」生效",
    "assistant.saved": "设置已保存",
    "assistant.keySaved": "已保存密钥（{mask}）；留空保持不变",
    "assistant.keyMissing": "还没有保存密钥",
    "assistant.configHint": "支持 OpenAI 兼容的 /chat/completions 接口，模型需要支持 tools/function calling。Key 只保存在本机 assistant_config.json，不会发到别处。",
    "assistant.external": "外部 Agent 接入",
    "assistant.backToChat": "返回对话",
    "assistant.placeholder": "描述你想做的项目，或让我改当前镜头的提示词…",
    "assistant.send": "发送",
    "assistant.boundary": "助理只创建/修改草稿；生成由你点「一键提交」。",
    "assistant.empty": "告诉我想拍什么：我会新建草稿、写好六字段提示词，并告诉你项目路径。\n也可以说「把当前镜头的 seed 换成 123，人物再近一点」。",
    "assistant.thinking": "助理正在调用工具…",
    "assistant.needMessage": "先写一句你想做什么。",
    "assistant.error": "助理出错：{msg}",
    "assistant.tools": "{n} 个工具调用",
    "assistant.openProject": "打开项目",
    "assistant.cleared": "已开始新对话",
    "assistant.configFirst": "先配置模型地址和 Key。",
    "agentApi.open": "外部 Agent 接入",
    "agentApi.title": "外部 Agent 接入",
    "agentApi.hint": "外部 agent 通过 MCP 接入工作台，拿到 h3_* 工具。内置 AI 助理在左侧「AI 助理」里；这里主要给 ZCode、Claude Desktop 等客户端使用。",
    "agentApi.zcodeTab": "ZCode / MCP",
    "agentApi.httpTab": "HTTP API",
    "agentApi.zcodeLabel": "本工作区配置（.zcode/config.json）",
    "agentApi.copyMcp": "复制 MCP 配置",
    "agentApi.copiedMcp": "MCP 配置已复制",
    "agentApi.copyPrompt": "复制接入指令",
    "agentApi.copiedPrompt": "接入指令已复制",
    "agentApi.openAgents": "打开 AGENTS.md",
    "agentApi.restartHint": "新开一个 ZCode 会话后，工具会以 mcp__h3lite__* 出现；其他 MCP 客户端把上面的 JSON 加进自己的配置即可。",
    "agentApi.httpHint": "没有 MCP 的自定义客户端可用 HTTP API；有 MCP 时优先用工具。",
    "agentApi.configWritten": "已写入 {path}",
    "agentApi.configMissing": "配置未写入：{path}",
    "agentApi.toolCount": "{n} 个工具",
    "agentApi.copy": "复制地址",
    "agentApi.copied": "地址已复制",
    "toast.draftCreated": "草稿已创建",
    "toast.needTitle": "先写一个项目名。",
    "toast.needIdea": "先写一句你想拍什么。",
    "agent.title": "Agent 编译",
    "agent.idea": "想法",
    "agent.ideaPlaceholder": "例如：成年角色，雨夜巷口，暖黄窗光与冷蓝街灯对比；她停下脚步，抬头看向楼上的灯。",
    "agent.prompt": "提示词（可选；留空则生成六字段骨架）",
    "agent.promptPlaceholder": "如果你已经有一版 prompt，直接贴在这里，编译时会原样使用。",
    "agent.refs": "参考图",
    "agent.previz": "白模 / previz",
    "agent.duration": "时长",
    "agent.aspect": "画幅",
    "agent.quality": "质量",
    "agent.aspectWide": "16:9 横屏",
    "agent.aspectTall": "9:16 竖屏",
    "agent.qualityFast": "快",
    "agent.qualityStandard": "标准",
    "agent.qualityHigh": "高",
    "agent.compile": "编译镜头卡",
    "agent.hint": "只决定路线、模板、画幅、帧数和参考槽位；提示词会先生成骨架，提交前可改。",
    "agent.noRefs": "项目里没有 refs/ 图片；Agent 会走 T2V。",
    "agent.needIdea": "写一个想法，或直接贴一版提示词。",
    "agent.compiling": "编译中…",
    "agent.done": "已编译：{reasons}",
    "agent.none": "无",
    "agent.reasonPreviz": "检测到 previz → Ref2VA（{shot}）",
    "agent.reasonRefs": "检测到 {n} 张参考图 → Ref2VA",
    "agent.reasonT2V": "没有参考图/previz → T2V",
    "agent.reasonFrames": "{duration}s → {frames} 请求帧",
    "agent.reasonQuality": "{quality} → {resolution}{profile}",
    "toast.projectCreated": "项目已创建",
    "toast.promptSaved": "提示词已保存",
    "toast.outputReady": "出片完成",
    "toast.failed": "生成失败",
    "toast.videoFailed": "视频加载失败，文件可能已被清理或仍在写入。",
    "toast.selectFirst": "先选择一个项目",
    "toast.selectShot": "先选择项目、合同和镜头",
    "toast.projectName": "先写一个项目名。",
    "time.now": "刚刚",
    "time.minutes": "{n} 分钟前",
    "time.hours": "{n} 小时前",
    "time.days": "{n} 天前",
    "common.close": "关闭",
    "view.project": "项目",
    "view.shots": "镜头板",
    "film.eyebrow": "项目影片",
    "film.empty": "还没有成片，先生成一个镜头。",
    "film.briefEmpty": "还没有项目简介。",
    "film.shots": "镜头",
    "film.outputs": "成片",
    "film.references": "参考",
    "film.previz": "白模",
    "film.prompts": "提示词",
    "assets.title": "项目资产",
    "assets.all": "全部",
    "assets.reference": "参考",
    "assets.referenceImage": "参考图",
    "assets.referenceVideo": "参考视频",
    "assets.previz": "白模",
    "assets.output": "成片",
    "assets.prompt": "提示词",
    "assets.empty": "还没有资产。",
    "assets.loading": "正在读取项目资产…",
    "assets.items": "{n} 个资产",
    "assets.usedBy": "被 {n} 个镜头使用",
    "assets.projectLevel": "项目级",
    "assets.unknownUse": "尚未关联镜头",
    "asset.usedBy": "被哪些镜头使用",
    "asset.related": "相关资产",
    "asset.openShot": "打开镜头",
    "asset.noUsedBy": "还没有镜头使用这个资产。",
    "asset.noRelated": "没有相关资产。",
    "asset.kind": "类型",
    "asset.size": "大小",
    "asset.shot": "镜头",
    "asset.seed": "seed",
    "asset.resolution": "画幅",
    "asset.promptPreview": "提示词预览",
    "asset.openFailed": "这条成片来自 show_manifest 的变体镜头，当前合同里没有直接对应的镜头。",
    "project.edit": "编辑项目",
    "project.editTitle": "编辑项目信息",
    "project.title": "项目名",
    "project.titlePlaceholder": "例如：独角兽拳击赛",
    "project.description": "项目简介",
    "project.descriptionPlaceholder": "用一两句话介绍这个项目…",
    "project.save": "保存",
    "project.saved": "项目信息已保存",
    "error.badResponse": "服务器返回了非 JSON 内容（HTTP {status}）",
  },
  en: {
    "brand.sub": "local video workbench",
    "top.search": "Search projects or shots…",
    "top.theme": "Toggle theme",
    "top.local": "LOCAL",
    "queue.open": "Task queue",
    "queue.eyebrow": "Local execution",
    "queue.title": "Task queue",
    "queue.active": "Running",
    "queue.failed": "Failed / interrupted",
    "queue.done": "Recently done",
    "queue.noActive": "No active task",
    "queue.noFailed": "No failed task",
    "queue.noDone": "No completed task yet",
    "queue.comfy": "ComfyUI · {running} running / {pending} pending",
    "queue.guardOn": "Queue guard on: one task at a time",
    "queue.guardOff": "Queue guard off",
    "queue.cancel": "Cancel",
    "queue.retryFast": "Retry fast",
    "queue.openProject": "Open",
    "queue.unknownProject": "Unknown project",
    "queue.profile": "profile {profile}",
    "queue.elapsed": "{time}",
    "rail.expand": "Expand sidebar",
    "rail.collapse": "Collapse sidebar",
    "rail.projects": "Projects",
    "rail.new": "New project",
    "rail.jobs": "Recent jobs",
    "rail.language": "Language",
    "rail.server": "ComfyUI · local",
    "rail.hint": "Prompt → submit → preview. The node graph stays backstage.",
    "rail.emptyProjects": "No matching projects",
    "rail.emptyJobs": "No jobs yet",
    "board.crumb": "Projects",
    "board.selectProject": "Select a project",
    "board.selectHint": "Start from a project on the left, or create one.",
    "board.refresh": "Refresh",
    "board.agent": "Agent",
    "board.contract": "Choose contract",
    "board.noShots": "No shots yet",
    "board.noShotsHint": "Choose a project with a show contract, or create one from a template.",
    "board.noMatch": "No matching shots",
    "board.noMatchHint": "Try another filter or clear the search.",
    "filter.all": "All",
    "filter.t2v": "T2V",
    "filter.ref2va": "Ref2VA",
    "filter.pending": "Pending",
    "filter.done": "Done",
    "filter.failed": "Failed",
    "inspector.emptyTitle": "Select a shot",
    "inspector.emptyHint": "Edit the prompt, inspect refs and previz, then submit.",
    "tabs.prompt": "Prompt",
    "tabs.assets": "Assets",
    "tabs.job": "Job",
    "prompt.placeholder": "Select a shot to load its prompt…",
    "prompt.save": "Save prompt",
    "prompt.loaded": "Loaded",
    "prompt.dirty": "Unsaved",
    "prompt.saved": "Saved",
    "prompt.chars": "{n} chars",
    "prompt.noFile": "No prompt file loaded",
    "assets.refs": "Reference images",
    "assets.previzContact": "Previz contact",
    "assets.previzVideo": "Previz video",
    "assets.empty": "This shot has no reference or previz assets.",
    "settings.route": "Route",
    "settings.aspect": "Aspect",
    "settings.frames": "Frames",
    "settings.seed": "seed",
    "settings.refs": "Refs",
    "settings.previz": "previz",
    "settings.prompt": "Prompt",
    "settings.apply": "Apply settings",
    "settings.saved": "Settings updated",
    "settings.steps": "Sampling steps",
    "settings.stepsDefault": "Default",
    "settings.steps4": "4 steps",
    "settings.steps6": "6 steps",
    "settings.steps8": "8 steps",
    "settings.stepsCustom": "Custom",
    "settings.stepsHint": "4 is fast, 6 is standard, 8 is high; you can also type a custom step count.",
    "settings.resolutionCustom": "Custom…",
    "settings.resolutionPlaceholder": "WxH, e.g. 1920x1080",
    "settings.badResolution": "Resolution must look like 1920x1080",
    "settings.badSteps": "Steps must be between 1 and 200",
    "settings.framesHint": "5s≈124 · 10s≈244 · 15s≈362; editable",
    "settings.badFrames": "Frames must be between 1 and 1000",
    "settings.badTemplate": "Template cannot be empty",
    "settings.randomSeed": "Random",
    "settings.chooseRefs": "Choose",
    "settings.seedKeep": "blank keeps current",
    "settings.fps": "fps",
    "settings.optional": "optional",
    "job.run": "Generate",
    "job.rerun": "Regenerate",
    "job.rerunTitle": "Use a new seed for another take",
    "job.rerunStarted": "New seed: {seed}. Generating another take.",
    "job.rerunBusy": "This take is still running. Wait for it to finish.",
    "job.cancel": "Cancel task",
    "job.cancelling": "Cancelling…",
    "job.cancelled": "Task cancelled",
    "job.retryFast": "Retry with fast",
    "job.retryStarted": "Resubmitted with fast profile",
    "job.cancelHint": "Cancelling interrupts the active ComfyUI prompt.",
    "job.restartRecovered": "The workbench recovered an interrupted task and refreshed its state.",
    "job.newTakeReady": "New take saved; previous takes kept",
    "take.title": "Takes",
    "take.count": "{n}",
    "take.compare": "Compare selected",
    "take.compareShort": "Compare",
    "take.compareTitle": "Compare takes side by side",
    "take.compareHint": "Pick 2–4 takes to play side by side; accepting only changes the flag, it never deletes other takes.",
    "take.accept": "Accept",
    "take.accepted": "Accepted",
    "take.unaccept": "Unaccept",
    "take.rerun": "New take from this",
    "take.empty": "No successful take yet.",
    "take.index": "Take {n}",
    "take.selected": "{n}/4 selected",
    "take.needTwo": "Select at least 2 takes",
    "take.tooMany": "Select at most 4 takes",
    "take.acceptedToast": "Take accepted",
    "take.unacceptedToast": "Take unaccepted",
    "take.rerunStarted": "Resubmitted from this take",
    "take.countBadge": "{n} takes",
    "take.chain": "Next shot",
    "take.chainStarted": "Created {shot}; review the prompt and submit",
    "take.chainBusy": "Extracting the last 20 frames…",
    "take.delete": "Delete",
    "take.deleteTitle": "Delete take",
    "take.deleteHint": "The take disappears from the list; other takes are untouched.",
    "take.deleteFile": "Also delete the video and contact sheet files (cannot be undone)",
    "take.deleteConfirm": "Delete",
    "take.deleted": "Take deleted",
    "job.nameLabel": "Task name",
    "job.rename": "Rename",
    "job.renameTitle": "Rename task",
    "job.renameHint": "Only changes the label in Recent tasks; project, shot and output are untouched.",
    "job.namePlaceholder": "e.g. hero close-up take 2",
    "job.renameSave": "Save",
    "job.renamed": "Task name updated",
    "job.nameEmptyHint": "leave blank to restore the default name",
    "job.renameTooltip": "Rename task",
    "job.idle": "Idle",
    "job.previewEmpty": "The finished video appears here.",
    "job.previewLabel": "Preview",
    "job.statusLabel": "Task status",
    "shot.settingsLabel": "Generation settings",
    "job.download": "Download video",
    "job.elapsed": "{n}s",
    "job.noPrompt": "no prompt",
    "job.generating": "Running · {time} elapsed",
    "job.eta": "{n} left",
    "job.almostDone": "Almost done",
    "job.queuedWait": "Waiting for ComfyUI",
    "job.doneAt": "Done · {time}",
    "progress.title": "Generation progress",
    "progress.shotsDone": "{done}/{total} shots done",
    "progress.allDone": "All done",
    "progress.running": "Generating {shot}",
    "progress.queued": "Waiting to generate {shot}",
    "progress.failedCount": "{n} failed",
    "progress.eta": "{n} left",
    "progress.elapsed": "{time} elapsed",
    "time.minutesShort": "{n} min",
    "status.idle": "Pending",
    "status.queued": "Queued",
    "status.running": "Running",
    "status.submitting": "Submitting",
    "status.success": "Done",
    "status.failed": "Failed",
    "status.cancelled": "Cancelled",
    "status.interrupted": "Interrupted",
    "status.verificationFailed": "Verification failed",
    "newProject.title": "New project draft",
    "newProject.hint": "Describe what you want to make. After the draft is created, edit the prompt and shot settings, then submit.",
    "newProject.name": "Project name",
    "newProject.namePlaceholder": "e.g. Rainy Night Courier",
    "newProject.description": "Description (optional)",
    "newProject.descriptionPlaceholder": "Describe this project in one or two sentences…",
    "newProject.idea": "What do you want to make?",
    "newProject.ideaPlaceholder": "e.g. an adult male courier on a rainy night at a neon alley; he stops his scooter and looks up at a warm window.",
    "newProject.refs": "Reference images (optional)",
    "newProject.previz": "White model / previz (optional)",
    "upload.refs": "Upload references",
    "upload.previz": "Upload previz video",
    "upload.manifest": "Upload previz manifest",
    "upload.dropHint": "Or drop images / previz videos / JSON here",
    "upload.uploading": "Uploading {name}…",
    "upload.done": "Uploaded {name}",
    "upload.failed": "Upload failed: {msg}",
    "upload.needProject": "Select a project first",
    "upload.needShot": "Select a shot first",
    "upload.attached": "Added to the current shot",
    "newProject.createDraft": "Create draft",
    "project.draft": "Draft",
    "shot.edit": "Edit shot",
    "shot.editTitle": "Edit shot settings",
    "shot.mode": "Route",
    "shot.resolution": "Resolution",
    "shot.frames": "Frames",
    "shot.template": "Template",
    "shot.profile": "profile",
    "shot.profileDefault": "Default (4 steps)",
    "shot.profileFast": "fast · 4 steps",
    "shot.profileBalanced": "balanced · 6 steps",
    "shot.profileQuality": "quality · 8 steps",
    "shot.refs": "References",
    "shot.refsHint": "Check the reference images to use, then click Save shot settings.",
    "shot.save": "Save shot settings",
    "shot.saved": "Shot settings saved",
    "shot.play": "Play output",
    "shot.noRefs": "No reference images yet; you can start with a T2V draft.",
    "assistant.open": "AI assistant",
    "assistant.title": "AI assistant",
    "assistant.eyebrow": "Built into the workbench",
    "assistant.settings": "Model settings",
    "assistant.newChat": "New chat",
    "assistant.notConfigured": "Not configured",
    "assistant.configured": "Configured · {model}",
    "assistant.preset": "Provider preset",
    "assistant.presetCustom": "Custom / pick a provider",
    "assistant.baseUrl": "Base URL",
    "assistant.apiKey": "API Key",
    "assistant.model": "Model",
    "assistant.temperature": "Temperature",
    "assistant.maxTokens": "Max tokens",
    "assistant.save": "Save settings",
    "assistant.test": "Test connection",
    "assistant.testing": "Testing…",
    "assistant.testOk": "Connected: {model} · {ms} ms",
    "assistant.testSaveHint": "click Save settings to apply",
    "assistant.saved": "Settings saved",
    "assistant.keySaved": "Key saved ({mask}); leave blank to keep it",
    "assistant.keyMissing": "No key saved yet",
    "assistant.configHint": "Uses an OpenAI-compatible /chat/completions endpoint; the model must support tools/function calling. The key stays in local assistant_config.json and is not sent anywhere else.",
    "assistant.external": "External agent connect",
    "assistant.backToChat": "Back to chat",
    "assistant.placeholder": "Describe the project you want, or ask me to rewrite the current shot prompt…",
    "assistant.send": "Send",
    "assistant.boundary": "The assistant only creates/edits drafts; generation waits for your Submit click.",
    "assistant.empty": "Tell me what you want to make: I will create a draft, write the six-field prompt, and tell you the project path.\nYou can also say “change the current shot seed to 123 and move the subject closer”.",
    "assistant.thinking": "The assistant is calling tools…",
    "assistant.needMessage": "Write what you want to do first.",
    "assistant.error": "Assistant error: {msg}",
    "assistant.tools": "{n} tool calls",
    "assistant.openProject": "Open project",
    "assistant.cleared": "Started a new chat",
    "assistant.configFirst": "Configure the model URL and key first.",
    "agentApi.open": "External agent connect",
    "agentApi.title": "External agent connect",
    "agentApi.hint": "External agents connect over MCP and get h3_* tools. The built-in assistant lives under “AI assistant”; this panel is for ZCode, Claude Desktop and similar clients.",
    "agentApi.zcodeTab": "ZCode / MCP",
    "agentApi.httpTab": "HTTP API",
    "agentApi.zcodeLabel": "Workspace config (.zcode/config.json)",
    "agentApi.copyMcp": "Copy MCP config",
    "agentApi.copiedMcp": "MCP config copied",
    "agentApi.copyPrompt": "Copy agent prompt",
    "agentApi.copiedPrompt": "Agent prompt copied",
    "agentApi.openAgents": "Open AGENTS.md",
    "agentApi.restartHint": "Start a new ZCode session and the tools appear as mcp__h3lite__*. Other MCP clients can paste the JSON above into their own config.",
    "agentApi.httpHint": "Custom clients without MCP can use the HTTP API; prefer the tools when MCP is available.",
    "agentApi.configWritten": "written to {path}",
    "agentApi.configMissing": "not written: {path}",
    "agentApi.toolCount": "{n} tools",
    "agentApi.copy": "Copy URL",
    "agentApi.copied": "URL copied",
    "toast.draftCreated": "Draft created",
    "toast.needTitle": "Enter a project name first.",
    "toast.needIdea": "Write what you want to make first.",
    "agent.title": "Agent compile",
    "agent.idea": "Idea",
    "agent.ideaPlaceholder": "e.g. an adult female lighthouse keeper on a stormy night, warm lamp, cold blue windows; she climbs into the lantern room, sets down the lamp, steadies the frame.",
    "agent.prompt": "Prompt (optional; leave empty to generate the six-field skeleton)",
    "agent.promptPlaceholder": "If you already have a prompt, paste it here and it will be used as-is.",
    "agent.refs": "References",
    "agent.previz": "White model / previz",
    "agent.duration": "Duration",
    "agent.aspect": "Aspect",
    "agent.quality": "Quality",
    "agent.aspectWide": "16:9 landscape",
    "agent.aspectTall": "9:16 portrait",
    "agent.qualityFast": "Fast",
    "agent.qualityStandard": "Standard",
    "agent.qualityHigh": "High",
    "agent.compile": "Compile shot card",
    "agent.hint": "Only decides route, template, aspect, frame count and reference slots; the prompt skeleton can be edited before submission.",
    "agent.noRefs": "No refs/ images in this project; Agent will use T2V.",
    "agent.needIdea": "Write an idea, or paste a full prompt.",
    "agent.compiling": "Compiling…",
    "agent.done": "Compiled: {reasons}",
    "agent.none": "None",
    "agent.reasonPreviz": "Previz detected → Ref2VA ({shot})",
    "agent.reasonRefs": "Detected {n} reference image(s) → Ref2VA",
    "agent.reasonT2V": "No refs/previz → T2V",
    "agent.reasonFrames": "{duration}s → {frames} frames",
    "agent.reasonQuality": "{quality} → {resolution}{profile}",
    "toast.projectCreated": "Project created",
    "toast.promptSaved": "Prompt saved",
    "toast.outputReady": "Video ready",
    "toast.failed": "Generation failed",
    "toast.videoFailed": "Video failed to load; the file may have been cleaned up or is still being written.",
    "toast.selectFirst": "Select a project first",
    "toast.selectShot": "Select a project, contract and shot first",
    "toast.projectName": "Enter a project name first.",
    "time.now": "just now",
    "time.minutes": "{n}m ago",
    "time.hours": "{n}h ago",
    "time.days": "{n}d ago",
    "common.close": "Close",
    "view.project": "Project",
    "view.shots": "Shots",
    "film.eyebrow": "Project film",
    "film.empty": "No finished video yet. Generate a shot first.",
    "film.briefEmpty": "No project brief yet.",
    "film.shots": "Shots",
    "film.outputs": "Videos",
    "film.references": "Refs",
    "film.previz": "Previz",
    "film.prompts": "Prompts",
    "assets.title": "Project assets",
    "assets.all": "All",
    "assets.reference": "Refs",
    "assets.referenceImage": "Reference image",
    "assets.referenceVideo": "Reference video",
    "assets.previz": "Previz",
    "assets.output": "Output",
    "assets.prompt": "Prompt",
    "assets.empty": "No assets yet.",
    "assets.loading": "Loading project assets…",
    "assets.items": "{n} assets",
    "assets.usedBy": "Used by {n} shot(s)",
    "assets.projectLevel": "Project level",
    "assets.unknownUse": "Not linked to a shot",
    "asset.usedBy": "Used by shots",
    "asset.related": "Related assets",
    "asset.openShot": "Open shot",
    "asset.noUsedBy": "No shot uses this asset yet.",
    "asset.noRelated": "No related assets.",
    "asset.kind": "Type",
    "asset.size": "Size",
    "asset.shot": "Shot",
    "asset.seed": "seed",
    "asset.resolution": "Resolution",
    "asset.promptPreview": "Prompt preview",
    "asset.openFailed": "This video belongs to a show_manifest variant that is not present in the current contract.",
    "project.edit": "Edit project",
    "project.editTitle": "Edit project info",
    "project.title": "Project title",
    "project.titlePlaceholder": "e.g. Unicorn Boxing Match",
    "project.description": "Description",
    "project.descriptionPlaceholder": "Describe this project in one or two sentences…",
    "project.save": "Save",
    "project.saved": "Project info saved",
    "error.badResponse": "Server returned non-JSON content (HTTP {status})",
  },
};

const STATUS_KEYS = {
  idle: "status.idle",
  queued: "status.queued",
  queued_or_running: "status.running",
  running: "status.running",
  submitting: "status.submitting",
  starting: "status.submitting",
  success: "status.success",
  completed: "status.success",
  failed: "status.failed",
  cancelled: "status.cancelled",
  interrupted: "status.interrupted",
  verification_failed: "status.verificationFailed",
};

const MODE_LABELS = { t2v: "T2V", ref2va: "Ref2VA", i2v: "I2V", fl2v: "FL2V" };

function t(key, vars = {}) {
  const table = I18N[state.lang] || I18N.zh;
  const template = table[key] ?? I18N.zh[key] ?? key;
  return String(template).replace(/\{(\w+)\}/g, (_, name) =>
    vars[name] == null ? `{${name}}` : String(vars[name])
  );
}

function statusLabel(value) {
  const key = String(value || "idle");
  const mapped = STATUS_KEYS[key] || STATUS_KEYS[normalizeStatus(key)] || key;
  return t(mapped);
}

function modeLabel(value) {
  return MODE_LABELS[String(value || "").toLowerCase()] || String(value || "—").toUpperCase();
}

function relativeTime(value) {
  const then = new Date(value).getTime();
  if (!Number.isFinite(then)) return "";
  const diff = Math.max(0, Date.now() - then);
  if (diff < 45_000) return t("time.now");
  if (diff < 3_600_000) return t("time.minutes", { n: Math.max(1, Math.round(diff / 60_000)) });
  if (diff < 86_400_000) return t("time.hours", { n: Math.round(diff / 3_600_000) });
  if (diff < 7 * 86_400_000) return t("time.days", { n: Math.round(diff / 86_400_000) });
  return new Date(then).toLocaleDateString(state.lang === "zh" ? "zh-CN" : "en-US", { month: "numeric", day: "numeric" });
}

function shotCountLabel(value) {
  const n = Number(value) || 0;
  return state.lang === "en" ? `${n} shot${n === 1 ? "" : "s"}` : `${n} 镜头`;
}

function shotsRatioLabel(shown, total) {
  if (state.lang === "en") return `${shown} / ${total} shot${total === 1 ? "" : "s"}`;
  return `${shown} / ${total} 个镜头`;
}

function usedByText(value) {
  const n = Number(value) || 0;
  if (state.lang === "en") return `Used by ${n} shot${n === 1 ? "" : "s"}`;
  return `被 ${n} 个镜头使用`;
}

function assetItemsText(value) {
  const n = Number(value) || 0;
  if (state.lang === "en") return `${n} asset${n === 1 ? "" : "s"}`;
  return `${n} 个资产`;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function mediaUrl(path) {
  return "/media?path=" + encodeURIComponent(path);
}

function normalizeStatus(value) {
  const text = String(value || "idle");
  if (text === "completed") return "success";
  if (text === "verification_failed" || text === "error" || text === "watch_timeout") return "failed";
  if (text === "queued_or_running") return "running";
  if (text === "starting") return "submitting";
  return text;
}

const TERMINAL_JOB_STATES = new Set(["success", "failed", "cancelled", "interrupted"]);
const ACTIVE_JOB_STATES = new Set(["starting", "submitting", "queued", "queued_or_running", "running"]);

function isTerminalJob(job) {
  return Boolean(job) && TERMINAL_JOB_STATES.has(normalizeStatus(job.state));
}

function isActiveJob(job) {
  return Boolean(job) && ACTIVE_JOB_STATES.has(String(job.state || ""));
}

function toast(message, kind = "") {
  const el = $("toast");
  el.textContent = message;
  el.className = "toast " + kind;
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 3200);
}

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(t("error.badResponse", { status: response.status }));
  }
  if (!response.ok || data.ok === false) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function applyTheme() {
  document.documentElement.dataset.theme = state.theme;
  localStorage.setItem("h3-studio-theme", state.theme);
}

function toggleTheme() {
  state.theme = state.theme === "light" ? "dark" : "light";
  applyTheme();
}

function applyRail() {
  const collapsed = state.rail === "collapsed";
  document.body.classList.toggle("rail-collapsed", collapsed);
  const button = $("railToggle");
  button.title = t(collapsed ? "rail.expand" : "rail.collapse");
  button.setAttribute("aria-label", button.title);
}

function toggleRail() {
  state.rail = state.rail === "collapsed" ? "expanded" : "collapsed";
  localStorage.setItem("h3-studio-rail", state.rail);
  applyRail();
}

function applyLanguage() {
  document.documentElement.lang = state.lang === "en" ? "en" : "zh-CN";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.title = t(el.dataset.i18nTitle);
  });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nAriaLabel));
  });
  document.querySelectorAll("#langSwitch button").forEach((button) => {
    button.classList.toggle("active", button.dataset.lang === state.lang);
  });
  applyRail();
}

function setLanguage(lang) {
  state.lang = lang === "en" ? "en" : "zh";
  localStorage.setItem("h3-studio-lang", state.lang);
  applyLanguage();
  refreshAfterLanguage();
}

function refreshAfterLanguage() {
  renderProjects();
  renderJobs();
  renderChips();
  renderProjectHeader();
  if (state.show) renderBoard();
  if (state.view === "project" && state.projectView) renderProjectOverview();
  if (state.assetId && !$("assetModal").hidden) renderAssetDetail(state.assetId);
  if (state.shot) {
    const status = normalizeStatus(state.shot.status);
    $("shotStatus").textContent = statusLabel(state.shot.status);
    $("shotStatus").className = "badge " + status;
    renderSettings(state.shot);
    renderAssets(state.shot);
  }
  renderSaveState();
  renderPromptCount();
  if (state.currentJob) {
    renderJob(state.currentJob, { notify: false });
  } else {
    $("jobState").textContent = t("job.idle");
    $("jobState").className = "badge idle";
  }
  if (!$("agentModal").hidden) $("agentMsg").textContent = t("agent.hint");
  if (state.assistantConfig) {
    const cfg = state.assistantConfig;
    $("assistantModelPill").textContent = cfg.configured
      ? t("assistant.configured", { model: cfg.model })
      : t("assistant.notConfigured");
    $("assistantModelPill").className = "badge " + (cfg.configured ? "success" : "idle");
  }
  if (!$("assistantPanel").hidden) renderAssistantMessages();
}

function latestProjectJob(project) {
  return state.jobs.find((job) => String(job.meta?.project || "") === project.path) || null;
}

function projectAttention(project) {
  const job = latestProjectJob(project);
  if (!job) return null;
  const status = normalizeStatus(job.state);
  if (["running", "queued", "submitting", "starting"].includes(status)) {
    const elapsed = job.elapsed_seconds ? ` · ${formatClock(job.elapsed_seconds)}` : "";
    return { cls: "running", label: `${statusLabel(job.state)}${elapsed}` };
  }
  if (["failed", "cancelled", "interrupted"].includes(status)) return { cls: "failed", label: statusLabel(job.state) };
  return null;
}

function renderProjects() {
  const query = state.search.trim().toLowerCase();
  const projects = state.projects.filter((project) => {
    if (!query) return true;
    return `${project.name} ${project.title || ""} ${(project.modes || []).join(" ")}`.toLowerCase().includes(query);
  });
  $("projectCount").textContent = projects.length === state.projects.length
    ? String(projects.length)
    : `${projects.length}/${state.projects.length}`;
  if (!projects.length) {
    $("projectList").innerHTML = `<div class="rail-empty">${esc(t("rail.emptyProjects"))}</div>`;
    return;
  }
  $("projectList").innerHTML = projects.map((project) => {
    const active = state.project && state.project.path === project.path;
    const displayTitle = project.title || project.name;
    const cover = project.cover
      ? `<img src="${mediaUrl(project.cover)}" alt="">`
      : `<span>${esc(displayTitle.slice(0, 1).toUpperCase())}</span>`;
    const modeText = (project.modes || []).map(modeLabel).join(" / ");
    const attention = projectAttention(project);
    const meta = [
      project.status === "draft" ? t("project.draft") : null,
      shotCountLabel(project.shots_count || 0),
      attention ? attention.label : modeText,
    ].filter(Boolean).join(" · ");
    const tooltip = [displayTitle, project.name, project.path, attention?.label].filter(Boolean).join("\n");
    return `
      <button class="project-card ${active ? "active" : ""}" data-project="${esc(project.path)}" title="${esc(tooltip)}">
        <span class="project-thumb">${cover}${attention ? `<i class="project-attention ${esc(attention.cls)}" title="${esc(attention.label)}"></i>` : ""}</span>
        <span class="project-info">
          <b>${esc(displayTitle)}</b>
          <span>${esc(meta)}</span>
        </span>
      </button>`;
  }).join("");
}

function defaultJobName(job) {
  const meta = job?.meta || {};
  const project = meta.project ? String(meta.project).split(/[\\/]/).pop() : "job";
  const shot = meta.shot_id || "";
  return `${project}${shot ? " · " + shot : ""}`;
}

function jobDisplayName(job) {
  return String(job?.name || "").trim() || defaultJobName(job);
}

function updateJobNameRow(job) {
  const label = $("jobNameLabel");
  const button = $("renameCurrentJob");
  if (!label || !button) return;
  if (!job) {
    label.textContent = "—";
    button.disabled = true;
    delete button.dataset.job;
    return;
  }
  label.textContent = jobDisplayName(job);
  button.disabled = false;
  button.dataset.job = job.id;
}

function renderJobs() {
  $("jobCount").textContent = state.jobs.length ? String(state.jobs.length) : "";
  const jobs = state.jobs.slice(0, 6);
  if (!jobs.length) {
    $("jobList").innerHTML = `<div class="rail-empty">${esc(t("rail.emptyJobs"))}</div>`;
    return;
  }
  $("jobList").innerHTML = jobs.map((job) => {
    const displayName = jobDisplayName(job);
    const dot = normalizeStatus(job.state);
    const label = statusLabel(job.state);
    const elapsed = isActiveJob(job) && job.elapsed_seconds ? ` · ${formatClock(job.elapsed_seconds)}` : "";
    const time = relativeTime(job.created_at);
    const active = state.jobId === job.id;
    const title = `${displayName} · ${label}${elapsed}${time ? " · " + time : ""}`;
    return `
      <div class="job-row ${active ? "active" : ""}" data-job="${esc(job.id)}">
        <button class="job-main" type="button" title="${esc(title)}">
          <span class="dot ${esc(dot)}"></span>
          <span class="job-name"><b>${esc(displayName)}</b><span class="${dot === "failed" ? "danger" : ""}">${esc(label + elapsed)}</span></span>
          <span class="job-time">${esc(time)}</span>
        </button>
        <button class="job-rename" type="button" data-job-rename="${esc(job.id)}" title="${esc(t("job.renameTooltip"))}">✎</button>
      </div>`;
  }).join("");
}

async function loadJobs() {
  try {
    const data = await api("/api/jobs");
    state.jobs = data.jobs || [];
    if (state.project && state.projectProgress && state.progressShow) {
      state.projectProgress = buildProjectProgress(state.project, state.progressShow);
      renderProjectProgress();
      if (state.projectProgress.active) {
        if (!state.progressTimer) scheduleProgressPoll();
      } else {
        stopProgressPoll();
      }
    }
    renderJobs();
    updateQueueBadge();
    if (state.queueOpen) renderQueue();
    if (state.projects.length) renderProjects();
  } catch {
    // keep the last list silently
  }
}

function projectLabelForPath(path) {
  const target = normalizePath(path);
  const project = state.projects.find((item) => normalizePath(item.path) === target);
  return project?.title || project?.name || t("queue.unknownProject");
}

function queueJobItem(job, kind) {
  const meta = job.meta || {};
  const project = projectLabelForPath(meta.project);
  const status = normalizeStatus(job.state);
  const profile = meta.profile || (job.command || []).find((item, index, arr) => arr[index - 1] === "--profile") || "";
  const bits = [
    meta.shot_id || "",
    profile ? t("queue.profile", { profile }) : "",
    meta.resolution || "",
    job.elapsed_seconds ? t("queue.elapsed", { time: formatClock(job.elapsed_seconds) }) : "",
  ].filter(Boolean);
  const error = job.error ? String(job.error).replace(/\s+/g, " ").slice(0, 140) : "";
  const actions = [];
  if (kind === "active") {
    actions.push(`<button class="mini-btn danger" data-queue-cancel="${esc(job.id)}">${esc(t("queue.cancel"))}</button>`);
  }
  if (kind === "failed") {
    actions.push(`<button class="mini-btn" data-queue-retry="${esc(job.id)}">${esc(t("queue.retryFast"))}</button>`);
  }
  actions.push(`<button class="mini-btn" data-queue-open="${esc(job.id)}">${esc(t("queue.openProject"))}</button>`);
  return `
    <article class="queue-item ${esc(status)}">
      <div class="queue-item-body">
        <div class="queue-item-top">
          <b>${esc(project)}</b>
          <span class="badge ${esc(status)}">${esc(statusLabel(job.state))}</span>
        </div>
        <div class="queue-item-meta">${esc(bits.join(" · "))}</div>
        ${error ? `<div class="queue-item-error">${esc(error)}</div>` : ""}
        <div class="queue-item-name">${esc(jobDisplayName(job))}</div>
      </div>
      <div class="queue-item-actions">${actions.join("")}</div>
    </article>`;
}

function renderQueue() {
  const jobs = state.jobs || [];
  const active = jobs.filter(isActiveJob);
  const failed = jobs.filter((job) => ["failed", "cancelled", "interrupted"].includes(normalizeStatus(job.state))).slice(0, 10);
  const done = jobs.filter((job) => normalizeStatus(job.state) === "success").slice(0, 6);
  const comfy = state.queueData?.comfyui;
  const guard = state.queueData?.guard;
  const running = comfy?.running?.length || 0;
  const pending = comfy?.pending?.length || 0;
  $("queueSummary").innerHTML = [
    comfy?.reachable
      ? `<span>${esc(t("queue.comfy", { running, pending }))}</span>`
      : `<span class="danger">${esc(t("queue.comfy", { running: "?", pending: "?" }))}</span>`,
    `<span>${esc(guard ? t("queue.guardOn") : t("queue.guardOff"))}</span>`,
  ].join("");
  $("queueActiveCount").textContent = active.length ? String(active.length) : "";
  $("queueFailedCount").textContent = failed.length ? String(failed.length) : "";
  $("queueDoneCount").textContent = done.length ? String(done.length) : "";
  $("queueActive").innerHTML = active.length
    ? active.map((job) => queueJobItem(job, "active")).join("")
    : `<div class="queue-empty">${esc(t("queue.noActive"))}</div>`;
  $("queueFailed").innerHTML = failed.length
    ? failed.map((job) => queueJobItem(job, "failed")).join("")
    : `<div class="queue-empty">${esc(t("queue.noFailed"))}</div>`;
  $("queueDone").innerHTML = done.length
    ? done.map((job) => queueJobItem(job, "done")).join("")
    : `<div class="queue-empty">${esc(t("queue.noDone"))}</div>`;
}

function updateQueueBadge() {
  const active = (state.jobs || []).filter(isActiveJob);
  const badge = $("queueBadge");
  if (!badge) return;
  badge.hidden = active.length === 0;
  badge.textContent = active.length > 9 ? "9+" : String(active.length);
  $("queueBtn")?.classList.toggle("has-active", active.length > 0);
}

async function refreshQueue() {
  try {
    const [jobsData, queueData] = await Promise.all([
      api("/api/jobs"),
      api("/api/queue").catch(() => null),
    ]);
    state.jobs = jobsData.jobs || [];
    state.queueData = queueData;
    renderJobs();
    updateQueueBadge();
    if (state.queueOpen) renderQueue();
  } catch (error) {
    if (state.queueOpen) toast(error.message, "error");
  }
}

function openQueue() {
  state.queueOpen = true;
  $("queueDrawer").hidden = false;
  $("queueScrim").hidden = false;
  renderQueue();
  refreshQueue();
  if (state.queueTimer) clearInterval(state.queueTimer);
  state.queueTimer = setInterval(refreshQueue, 4000);
}

function closeQueue() {
  state.queueOpen = false;
  $("queueDrawer").hidden = true;
  $("queueScrim").hidden = true;
  if (state.queueTimer) {
    clearInterval(state.queueTimer);
    state.queueTimer = null;
  }
}

async function cancelQueueJob(jobId) {
  try {
    await api("/api/job/cancel", { method: "POST", body: JSON.stringify({ id: jobId }) });
    toast(t("job.cancelled"), "ok");
    await refreshQueue();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function retryQueueJob(jobId) {
  try {
    await api("/api/job/retry", { method: "POST", body: JSON.stringify({ id: jobId, profile: "fast" }) });
    toast(t("job.retryStarted"), "ok");
    await refreshQueue();
  } catch (error) {
    toast(error.message, "error");
  }
}

function openRenameJob(jobId) {
  const job = state.jobs.find((item) => item.id === jobId)
    || (state.currentJob?.id === jobId ? state.currentJob : null);
  if (!job) {
    toast(t("toast.failed"), "error");
    return;
  }
  state.renameJobId = job.id;
  const input = $("renameJobInput");
  input.value = job.name || "";
  input.placeholder = defaultJobName(job);
  $("renameJobMsg").textContent = t("job.nameEmptyHint");
  $("renameJobModal").hidden = false;
  setTimeout(() => {
    input.focus();
    input.select();
  }, 30);
}

async function saveJobName() {
  if (!state.renameJobId) return;
  const name = $("renameJobInput").value.trim();
  const button = $("saveJobName");
  button.disabled = true;
  try {
    const data = await api("/api/job/name", {
      method: "POST",
      body: JSON.stringify({ id: state.renameJobId, name }),
    });
    const job = data.job;
    const index = state.jobs.findIndex((item) => item.id === job.id);
    if (index >= 0) state.jobs[index] = job;
    else state.jobs.unshift(job);
    if (state.currentJob?.id === job.id) {
      state.currentJob = job;
      renderJob(job, { notify: false });
    }
    renderJobs();
    updateJobNameRow(state.currentJob);
    $("renameJobModal").hidden = true;
    state.renameJobId = null;
    toast(t("job.renamed"), "ok");
  } catch (error) {
    $("renameJobMsg").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function normalizePath(value) {
  return String(value || "").replace(/\//g, "\\").replace(/\\+$/, "").toLowerCase();
}

function jobMatchesProject(job, project) {
  return Boolean(project && normalizePath(job?.meta?.project) === normalizePath(project.path));
}

function median(values) {
  const list = values
    .map((value) => Number(value))
    .filter((value) => Number.isFinite(value) && value > 0)
    .sort((a, b) => a - b);
  if (!list.length) return 0;
  const mid = Math.floor(list.length / 2);
  return list.length % 2 ? list[mid] : (list[mid - 1] + list[mid]) / 2;
}

function expectedShotSeconds(projectPath) {
  const target = normalizePath(projectPath);
  const durations = state.jobs
    .filter((job) => normalizePath(job.meta?.project) === target)
    .filter((job) => ["success", "completed"].includes(normalizeStatus(job.state)))
    .map((job) => Number(job.elapsed_seconds))
    .filter((value) => Number.isFinite(value) && value > 5);
  return median(durations) || 180;
}

function formatClock(value) {
  const total = Math.max(0, Math.round(Number(value) || 0));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function formatMinutes(value) {
  return t("time.minutesShort", { n: Math.max(1, Math.ceil(Number(value || 0) / 60)) });
}

function latestShotJobs(project) {
  const byShot = new Map();
  for (const job of state.jobs) {
    if (!jobMatchesProject(job, project)) continue;
    const shotId = job.meta?.shot_id;
    if (!shotId || byShot.has(shotId)) continue;
    byShot.set(shotId, job);
  }
  return byShot;
}

function buildProjectProgress(project, show) {
  const shots = show?.shots || [];
  if (!project || !shots.length) return null;
  const jobs = latestShotJobs(project);
  const expected = expectedShotSeconds(project.path);
  let completed = 0;
  let failed = 0;
  let runningFraction = 0;
  let active = null;
  const rows = shots.map((shot) => {
    const job = jobs.get(shot.id) || null;
    const jobState = job ? normalizeStatus(job.state) : "";
    const shotState = normalizeStatus(shot.status);
    let status = jobState || shotState || "idle";
    if (status === "success" || status === "completed") {
      status = "success";
      completed += 1;
    } else if (status === "failed" || status === "cancelled" || status === "interrupted") {
      status = "failed";
      failed += 1;
    } else if (["running", "queued", "submitting", "starting"].includes(status)) {
      if (status === "running" || jobState === "queued_or_running") {
        const elapsed = Number(job?.elapsed_seconds || 0);
        runningFraction += Math.min(0.95, Math.max(0.03, elapsed / expected));
        status = "running";
        if (!active) active = { shotId: shot.id, status: "running", job, elapsed };
      } else {
        status = "queued";
        if (!active) active = { shotId: shot.id, status: "queued", job, elapsed: Number(job?.elapsed_seconds || 0) };
      }
    } else {
      status = "idle";
    }
    return { id: shot.id, status, job, elapsed: Number(job?.elapsed_seconds || 0) };
  });
  const total = shots.length;
  const percent = total ? Math.min(100, Math.round(((completed + runningFraction) / total) * 100)) : 0;
  const nearestActive = rows.find((row) => row.status === "running")
    || rows.find((row) => row.status === "queued")
    || null;
  if (!active && nearestActive) {
    active = { shotId: nearestActive.id, status: nearestActive.status, job: nearestActive.job, elapsed: nearestActive.elapsed };
  }
  const remainingShots = Math.max(0, total - completed);
  const etaSeconds = active ? Math.max(0, remainingShots * expected - active.elapsed) : null;
  return {
    total,
    completed,
    failed,
    active,
    rows,
    percent,
    expected,
    etaSeconds,
    allDone: completed === total,
  };
}

function renderProjectProgress() {
  const panel = $("projectProgress");
  const model = state.projectProgress;
  if (!panel) return;
  if (!model || (model.total <= 1 && !model.active)) {
    panel.hidden = true;
    return;
  }
  panel.hidden = false;
  $("progressPercent").textContent = `${model.percent}%`;
  $("progressBar").style.width = `${model.percent}%`;
  $("progressBar").classList.toggle("failed", Boolean(model.failed) && !model.active && model.completed === 0);
  $("progressTrack").classList.toggle("indeterminate", Boolean(model.active && model.active.status === "queued"));
  const parts = [];
  if (model.allDone) {
    parts.push(t("progress.allDone"));
  } else {
    parts.push(t("progress.shotsDone", { done: model.completed, total: model.total }));
    if (model.active) {
      parts.push(t(model.active.status === "queued" ? "progress.queued" : "progress.running", { shot: model.active.shotId }));
    }
    if (model.failed) parts.push(t("progress.failedCount", { n: model.failed }));
  }
  $("progressText").textContent = parts.join(" · ");
  if (model.active) {
    const bits = [t("progress.elapsed", { time: formatClock(model.active.elapsed) })];
    if (model.etaSeconds != null && model.etaSeconds > 0) bits.push(t("progress.eta", { n: formatMinutes(model.etaSeconds) }));
    $("progressEta").textContent = bits.join(" · ");
  } else {
    $("progressEta").textContent = "";
  }
  const dots = { success: "✓", failed: "✕", running: "●", queued: "◌", idle: "○" };
  $("progressShots").innerHTML = model.rows.map((row) => {
    const current = model.active && model.active.shotId === row.id ? " current" : "";
    const title = row.status === "running" && row.elapsed
      ? `${statusLabel(row.status)} · ${formatClock(row.elapsed)}`
      : statusLabel(row.status);
    return `<button class="shot-progress-chip ${esc(row.status)}${current}" data-progress-shot="${esc(row.id)}" title="${esc(title)}"><span class="shot-progress-dot">${dots[row.status] || "○"}</span>${esc(row.id)}</button>`;
  }).join("");
}

function stopProgressPoll() {
  if (state.progressTimer) {
    clearTimeout(state.progressTimer);
    state.progressTimer = null;
  }
}

function scheduleProgressPoll() {
  stopProgressPoll();
  if (!state.project || !state.projectProgress || !state.projectProgress.active) return;
  state.progressTimer = setTimeout(() => {
    state.progressTimer = null;
    refreshProjectProgress();
  }, 3000);
}

async function refreshProjectProgress() {
  if (!state.project || state.progressLoading) return;
  const project = state.project;
  const showName = $("showSelect").value || project.default_show || (project.shows || [])[0];
  if (!showName) return;
  const showPath = project.path.replace(/[\\/]+$/, "") + "/" + showName;
  state.progressLoading = true;
  try {
    const [showData, jobsData] = await Promise.all([
      api("/api/show?path=" + encodeURIComponent(showPath)),
      api("/api/jobs"),
    ]);
    if (!state.project || state.project.path !== project.path || $("showSelect").value !== showName) return;
    if (Array.isArray(jobsData.jobs)) state.jobs = jobsData.jobs;
    state.progressShow = showData.show;
    const previousDone = state.progressDone;
    const model = buildProjectProgress(project, showData.show);
    state.projectProgress = model;
    renderProjectProgress();
    renderJobs();
    renderProjects();
    if (previousDone >= 0 && model && model.completed > previousDone) {
      state.show = showData.show;
      renderBoard();
      loadProjectView();
    }
    state.progressDone = model ? model.completed : 0;
    if (model && model.active) scheduleProgressPoll();
    else stopProgressPoll();
  } catch {
    if (state.projectProgress && state.projectProgress.active) scheduleProgressPoll();
  } finally {
    state.progressLoading = false;
  }
}

function renderChips() {
  const items = [
    ["all", t("filter.all")],
    ["t2v", t("filter.t2v")],
    ["ref2va", t("filter.ref2va")],
    ["idle", t("filter.pending")],
    ["success", t("filter.done")],
    ["failed", t("filter.failed")],
  ];
  $("filterChips").innerHTML = items.map(([value, label]) =>
    `<button class="chip ${state.filter === value ? "active" : ""}" data-filter="${value}">${esc(label)}</button>`
  ).join("");
}

function renderProjectHeader() {
  if (!state.project) {
    $("crumbProject").textContent = "—";
    $("projectTitle").textContent = t("board.selectProject");
    $("projectMeta").textContent = t("board.selectHint");
    $("projectDraftBadge").hidden = true;
    document.title = "H3Lite Studio";
    return;
  }
  const displayTitle = state.project.title || state.project.name;
  $("crumbProject").textContent = displayTitle;
  $("projectTitle").textContent = displayTitle;
  $("projectDraftBadge").hidden = state.project.status !== "draft";
  const modes = (state.project.modes || []).map(modeLabel).join(" / ");
  $("projectMeta").textContent = [
    state.project.status === "draft" ? t("project.draft") : null,
    shotCountLabel(state.project.shots_count || 0),
    modes,
    state.project.path,
  ].filter(Boolean).join(" · ");
  document.title = `${displayTitle} · H3Lite Studio`;
}

function renderSaveState() {
  const label = t(state.saveState.key);
  $("saveState").textContent = state.saveState.time ? `${label} · ${state.saveState.time}` : label;
}

function setSaveState(key, time = null) {
  state.saveState = { key, time };
  renderSaveState();
}

function renderPromptCount() {
  if (!state.promptAbs) {
    $("promptCount").textContent = "";
    return;
  }
  $("promptCount").textContent = t("prompt.chars", { n: $("promptText").value.length });
}

function filteredShots() {
  if (!state.show) return [];
  const query = state.search.trim().toLowerCase();
  return (state.show.shots || []).filter((shot) => {
    const status = normalizeStatus(shot.status);
    if (state.filter === "t2v" && String(shot.mode).toLowerCase() !== "t2v") return false;
    if (state.filter === "ref2va" && String(shot.mode).toLowerCase() !== "ref2va") return false;
    if (state.filter === "idle" && status !== "idle") return false;
    if (state.filter === "success" && status !== "success") return false;
    if (state.filter === "failed" && status !== "failed") return false;
    if (query) {
      const haystack = `${shot.id} ${shot.mode} ${shot.prompt} ${shot.status}`.toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });
}

function shotCard(shot) {
  const active = state.shot && state.shot.id === shot.id;
  const status = normalizeStatus(shot.status);
  const takes = Array.isArray(shot.takes) ? shot.takes : [];
  const accepted = takes.find((take) => take && take.accepted);
  const thumb = shot.thumbnail
    ? `<img src="${mediaUrl(shot.thumbnail)}" alt="">`
    : `<div class="placeholder">${esc(modeLabel(shot.mode))}</div>`;
  const prompt = shot.prompt ? String(shot.prompt).replace(/^prompts\//, "") : t("job.noPrompt");
  const play = shot.output
    ? `<span class="shot-play" data-shot-play="${esc(shot.id)}" role="button" title="${esc(t("shot.play"))}" aria-label="${esc(t("shot.play"))}">▶</span>`
    : "";
  const takeBadge = takes.length
    ? `<span class="badge take-badge">${esc(t("take.countBadge", { n: takes.length }))}</span>`
    : "";
  const acceptedBadge = accepted
    ? `<span class="badge success">${esc(t("take.accepted"))}</span>`
    : "";
  return `
    <button class="shot-card ${active ? "active" : ""}" data-shot="${esc(shot.id)}">
      <div class="shot-thumb">
        ${thumb}
        ${play}
        <div class="thumbs-badges">
          <span class="badge ${esc(status)}">${esc(statusLabel(shot.status))}</span>
          <span class="badge">${esc(modeLabel(shot.mode))}</span>
          ${acceptedBadge}
          ${takeBadge}
        </div>
      </div>
      <div class="shot-body">
        <div class="shot-top"><h3>${esc(shot.id)}</h3><span>${esc(shot.template || "")}</span></div>
        <p class="shot-prompt">${esc(prompt)}</p>
        <div class="shot-meta">
          <span>${esc(shot.resolution || "—")}</span>
          <span>${shot.duration_s ? Number(shot.duration_s).toFixed(2) + "s" : "—"}</span>
          <span>${esc(shot.length || "—")}f</span>
          <span>seed ${esc(shot.seed ?? "—")}</span>
        </div>
      </div>
    </button>`;
}

function renderBoard() {
  const shots = filteredShots();
  const projectMode = state.view === "project" && Boolean(state.project);
  $("shotCount").textContent = shotsRatioLabel(shots.length, (state.show?.shots || []).length);
  $("shotGrid").innerHTML = shots.map(shotCard).join("");
  $("shotGrid").hidden = projectMode || shots.length === 0;
  $("boardEmpty").hidden = projectMode || shots.length !== 0;
  if (!projectMode && shots.length === 0) {
    const filtering = state.filter !== "all" || Boolean(state.search.trim());
    const title = filtering ? t("board.noMatch") : t("board.noShots");
    const hint = filtering ? t("board.noMatchHint") : t("board.noShotsHint");
    $("boardEmpty").innerHTML = `<div class="empty-mark">◌</div><h2>${esc(title)}</h2><p>${esc(hint)}</p>`;
  }
}

function isVideoPath(value) {
  return [".mp4", ".mov", ".webm", ".m4v"].includes(String(value || "").toLowerCase().slice(-5))
    || /\.(mp4|mov|webm|m4v)$/i.test(String(value || ""));
}

function assetKindLabel(asset) {
  if (asset.kind === "reference") {
    return t(isVideoPath(asset.path) ? "assets.referenceVideo" : "assets.referenceImage");
  }
  return t("assets." + asset.kind);
}

function formatBytes(value) {
  const size = Number(value) || 0;
  if (size < 1024) return `${size} B`;
  if (size < 1024 ** 2) return `${(size / 1024).toFixed(1)} KB`;
  if (size < 1024 ** 3) return `${(size / 1024 ** 2).toFixed(1)} MB`;
  return `${(size / 1024 ** 3).toFixed(2)} GB`;
}

function setView(view, options = {}) {
  state.view = view === "shots" ? "shots" : "project";
  localStorage.setItem("h3-studio-view", state.view);
  const projectMode = state.view === "project" && Boolean(state.project);
  document.body.classList.toggle("project-view", projectMode);
  document.querySelectorAll("#viewSwitch button").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === state.view);
  });
  $("filterChips").hidden = projectMode;
  $("shotCount").hidden = projectMode;
  $("projectOverview").hidden = !projectMode;
  if (projectMode) {
    $("shotGrid").hidden = true;
    $("boardEmpty").hidden = true;
    if (state.projectView) renderProjectOverview();
    else loadProjectView();
  } else {
    $("shotGrid").hidden = false;
    renderBoard();
  }
  const board = document.querySelector(".board");
  if (board) board.scrollTop = 0;
  if (options.focusInspector && window.innerWidth <= 1080 && state.shot) {
    $("inspector").classList.add("open");
  }
}

async function loadProjectView() {
  if (!state.project) return;
  const projectPath = state.project.path;
  $("projectAssetGrid").innerHTML = `<div class="preview-empty">${esc(t("assets.loading"))}</div>`;
  $("assetEmpty").hidden = true;
  try {
    const data = await api("/api/assets?path=" + encodeURIComponent(projectPath));
    if (!state.project || state.project.path !== projectPath) return;
    state.projectView = data.view;
    state.assetFilter = "all";
    if (state.view === "project") renderProjectOverview();
    refreshProjectProgress();
  } catch (error) {
    if (!state.project || state.project.path !== projectPath) return;
    $("projectAssetGrid").innerHTML = `<div class="preview-empty">${esc(error.message)}</div>`;
    toast(error.message, "error");
  }
}

function renderProjectOverview() {
  const view = state.projectView;
  if (!view) return;
  const counts = view.folders || {};
  const hero = view.hero;
  const heroEl = $("filmHero");
  if (hero && hero.path) {
    if (hero.kind === "video") {
      const existing = heroEl.querySelector("video");
      if (!existing || existing.dataset.path !== hero.path) {
        const poster = hero.poster ? ` poster="${esc(mediaUrl(hero.poster))}"` : "";
        heroEl.innerHTML = `<video data-path="${esc(hero.path)}" controls playsinline preload="auto"${poster} src="${mediaUrl(hero.path)}"></video>`;
      }
    } else {
      const existing = heroEl.querySelector("img");
      if (!existing || existing.dataset.path !== hero.path) {
        heroEl.innerHTML = `<img data-path="${esc(hero.path)}" src="${mediaUrl(hero.path)}" alt="${esc(view.name || "")}">`;
      }
    }
  } else {
    heroEl.innerHTML = `<div class="film-empty">${esc(t("film.empty"))}</div>`;
  }
  $("filmBrief").textContent = view.brief || t("film.briefEmpty");
  const stats = [
    [t("film.shots"), view.shots_count || 0],
    [t("film.outputs"), counts.output || 0],
    [t("film.references"), counts.reference || 0],
    [t("film.previz"), counts.previz || 0],
    [t("film.prompts"), counts.prompt || 0],
  ];
  $("filmStats").innerHTML = stats.map(([label, value]) =>
    `<div class="film-stat"><b>${esc(value)}</b><span>${esc(label)}</span></div>`
  ).join("");
  renderAssetFilterChips();
  renderAssetGallery();
  renderProjectProgress();
}

function renderAssetFilterChips() {
  const view = state.projectView;
  if (!view) return;
  const counts = view.folders || {};
  const items = [
    ["all", t("assets.all"), counts.all || 0],
    ["reference", t("assets.reference"), counts.reference || 0],
    ["previz", t("assets.previz"), counts.previz || 0],
    ["output", t("assets.output"), counts.output || 0],
    ["prompt", t("assets.prompt"), counts.prompt || 0],
  ];
  $("assetFilterChips").innerHTML = items.map(([value, label, count]) =>
    `<button class="chip ${state.assetFilter === value ? "active" : ""}" data-asset-filter="${value}">${esc(label)} <span class="chip-count">${count}</span></button>`
  ).join("");
}

function assetCard(asset) {
  const video = isVideoPath(asset.path);
  const thumb = asset.thumb || (asset.kind !== "prompt" && !video ? asset.path : null);
  const used = (asset.used_by || []).length;
  const take = Boolean(asset.take_id);
  const meta = take
    ? [
        asset.accepted ? t("take.accepted") : "",
        asset.seed != null ? `seed ${asset.seed}` : "",
        asset.profile || "",
      ].filter(Boolean).join(" · ") || t("assets.unknownUse")
    : asset.scope === "project"
      ? t("assets.projectLevel")
      : used
        ? usedByText(used)
        : t("assets.unknownUse");
  let visual;
  if (asset.kind === "prompt") {
    visual = `<div class="asset-doc"><span>TXT</span><p>${esc(String(asset.text || "").slice(0, 90))}</p></div>`;
  } else if (thumb) {
    visual = `<img src="${mediaUrl(thumb)}" alt="" loading="lazy">`;
  } else {
    visual = `<div class="asset-placeholder">${esc(assetKindLabel(asset))}</div>`;
  }
  const badge = take ? `Take ${asset.take_index || ""}`.trim() : assetKindLabel(asset);
  return `
    <button class="asset-card ${take ? "asset-take-card" : ""} ${asset.accepted ? "accepted" : ""}" data-asset-id="${esc(asset.id)}" title="${esc(asset.name)}">
      <div class="asset-thumb">
        ${visual}
        <span class="badge asset-kind">${esc(badge)}</span>
        ${asset.accepted ? `<span class="badge success asset-accepted">${esc(t("take.accepted"))}</span>` : ""}
        ${video ? `<span class="asset-play">▶</span>` : ""}
      </div>
      <div class="asset-card-body">
        <b>${esc(asset.name)}</b>
        <span>${esc(meta)}</span>
      </div>
    </button>`;
}

function renderAssetGallery() {
  const view = state.projectView;
  if (!view) return;
  const assets = (view.assets || []).filter((asset) =>
    state.assetFilter === "all" || asset.kind === state.assetFilter
  );
  $("assetCount").textContent = assetItemsText(assets.length);
  $("projectAssetGrid").innerHTML = assets.map(assetCard).join("");
  $("assetEmpty").hidden = assets.length !== 0;
}

function openAsset(assetId) {
  if (!state.projectView) return;
  state.assetId = assetId;
  renderAssetDetail(assetId);
  $("assetModal").hidden = false;
  const video = $("assetPreview").querySelector("video");
  if (video) video.play().catch(() => {});
}

function closeAsset() {
  $("assetPreview").innerHTML = "";
  $("assetModal").hidden = true;
  state.assetId = null;
}

function openShotFromAsset(shotId) {
  if (!shotId) return;
  const exists = (state.show?.shots || []).some((shot) => shot.id === shotId);
  if (!exists) {
    toast(t("asset.openFailed"), "error");
    return;
  }
  closeAsset();
  setView("shots", { focusInspector: true });
  selectShot(shotId).catch((error) => toast(error.message, "error"));
}

function renderAssetDetail(assetId) {
  const view = state.projectView;
  if (!view) return;
  const asset = (view.assets || []).find((item) => item.id === assetId);
  if (!asset) return;
  state.assetId = assetId;
  const meta = [
    [t("asset.kind"), asset.take_id ? `Take ${asset.take_index || ""}`.trim() : assetKindLabel(asset)],
    [t("asset.size"), formatBytes(asset.size)],
  ];
  if (asset.take_id) meta.push([t("take.accepted"), asset.accepted ? t("take.accepted") : "—"]);
  if (asset.shot_id) meta.push([t("asset.shot"), asset.shot_id]);
  if (asset.seed != null) meta.push([t("asset.seed"), String(asset.seed)]);
  if (asset.profile) meta.push(["profile", String(asset.profile)]);
  if (asset.width && asset.height) meta.push([t("asset.resolution"), `${asset.width}x${asset.height}`]);
  if (asset.scope === "project") meta.push([t("asset.usedBy"), t("assets.projectLevel")]);
  $("assetKind").textContent = asset.take_id ? `Take ${asset.take_index || ""}`.trim() : assetKindLabel(asset);
  $("assetKind").className = "badge " + (asset.kind === "output" ? "success" : "");
  $("assetTitle").textContent = asset.name;
  $("assetMeta").innerHTML = meta.map(([key, value]) =>
    `<div class="asset-meta-row"><span>${esc(key)}</span><b>${esc(value)}</b></div>`
  ).join("");
  if (isVideoPath(asset.path)) {
    const poster = asset.thumb ? ` poster="${esc(mediaUrl(asset.thumb))}"` : "";
    $("assetPreview").innerHTML = `<video controls playsinline preload="auto"${poster} src="${mediaUrl(asset.path)}"></video>`;
  } else if (asset.kind === "prompt") {
    $("assetPreview").innerHTML = `<div class="asset-prompt-wrap"><div class="eyebrow">${esc(t("asset.promptPreview"))}</div><pre class="asset-prompt">${esc(asset.text || t("film.briefEmpty"))}</pre></div>`;
  } else {
    $("assetPreview").innerHTML = `<img src="${mediaUrl(asset.path)}" alt="${esc(asset.name)}">`;
  }

  const showShotIds = new Set((state.show?.shots || []).map((shot) => shot.id));
  const used = asset.used_by || [];
  $("assetUsedBy").innerHTML = used.length
    ? used.map((shotId) =>
        `<button class="shot-chip ${showShotIds.has(shotId) ? "" : "orphan"}" data-shot-id="${esc(shotId)}">${esc(shotId)}</button>`
      ).join("")
    : `<div class="asset-hint">${esc(t("asset.noUsedBy"))}</div>`;

  const related = (asset.related_ids || [])
    .map((id) => (view.assets || []).find((item) => item.id === id))
    .filter(Boolean);
  $("assetRelated").innerHTML = related.length
    ? related.slice(0, 8).map((item) => {
        const thumb = item.thumb || (item.kind !== "prompt" && !isVideoPath(item.path) ? item.path : null);
        return `
          <button class="related-card" data-related-id="${esc(item.id)}" title="${esc(item.name)}">
            ${thumb ? `<img src="${mediaUrl(thumb)}" alt="" loading="lazy">` : `<span class="related-doc">TXT</span>`}
            <span>${esc(item.name)}</span>
          </button>`;
      }).join("")
    : `<div class="asset-hint">${esc(t("asset.noRelated"))}</div>`;

  const openable = used.find((shotId) => showShotIds.has(shotId));
  $("assetOpenShot").hidden = !openable;
  $("assetOpenShot").dataset.shotId = openable || "";
}

async function openProject(path, options = {}) {
  const data = await api("/api/project?path=" + encodeURIComponent(path));
  state.project = data.project;
  state.show = null;
  state.shot = null;
  state.jobId = null;
  state.currentJob = null;
  state.projectView = null;
  state.projectProgress = null;
  state.progressShow = null;
  state.progressDone = -1;
  state.progressLoading = false;
  state.assetId = null;
  stopProgressPoll();
  $("assetModal").hidden = true;
  $("projectOverview").hidden = true;
  $("agentBtn").disabled = false;
  $("editProjectBtn").disabled = false;
  renderProjectHeader();
  renderProjects();
  $("projectList").querySelector(".project-card.active")?.scrollIntoView({ block: "nearest" });
  const url = new URL(window.location.href);
  url.searchParams.set("project", state.project.name);
  history.replaceState(null, "", url);
  localStorage.setItem("h3-studio-project", state.project.name);
  const shows = state.project.shows || [];
  $("showSelect").innerHTML = shows.map((name) => `<option value="${esc(name)}">${esc(name)}</option>`).join("");
  const defaultShow = options.show || state.project.default_show || shows[0];
  if (defaultShow) {
    $("showSelect").value = defaultShow;
    await openShow(defaultShow);
  } else {
    $("shotGrid").innerHTML = "";
    $("shotGrid").hidden = true;
    $("boardEmpty").hidden = false;
  }
  setView(state.view);
}

async function openShow(name) {
  if (!state.project) return;
  const showPath = state.project.path.replace(/[\\/]+$/, "") + "/" + name;
  const data = await api("/api/show?path=" + encodeURIComponent(showPath));
  state.show = data.show;
  $("showSelect").value = name;
  renderChips();
  renderBoard();
  const shots = state.show.shots || [];
  if (state.shot && shots.some((shot) => shot.id === state.shot.id)) {
    selectShot(state.shot.id);
  } else if (shots.length) {
    selectShot(shots[0].id);
  } else {
    state.shot = null;
    showInspectorEmpty();
  }
  state.progressDone = -1;
  state.projectProgress = null;
  state.progressLoading = false;
  renderProjectProgress();
  refreshProjectProgress();
}

function showInspectorEmpty() {
  $("inspectorBody").hidden = true;
  $("inspectorEmpty").hidden = false;
  $("inspector").classList.remove("open");
}

function settingsOptions(options, current) {
  return options.map((option) => {
    const value = String(option.value);
    return `<option value="${esc(value)}" ${value === String(current) ? "selected" : ""}>${esc(option.label)}</option>`;
  }).join("");
}

function renderSettings(shot) {
  const mode = String(shot.mode || "t2v").toLowerCase();
  const template = shot.template || (mode === "ref2va" ? "h3_c_ref2va768" : "h3_c_t2va768");
  const resolution = shot.resolution || "1344x768";
  const length = Number(shot.length || 124);
  const profile = shot.profile || "";
  const customSteps = Number(shot.steps) > 0 ? Number(shot.steps) : null;
  const seed = shot.seed ?? "";
  const refs = (shot.ref_images || []).length;

  const modes = [
    { value: "t2v", label: modeLabel("t2v") },
    { value: "ref2va", label: modeLabel("ref2va") },
  ];
  const presetResolutions = ["1344x768", "768x1344", "640x352", "352x640"];
  const customResolution = !presetResolutions.includes(resolution);
  const resolutions = [
    { value: "1344x768", label: "1344×768 · 16:9" },
    { value: "768x1344", label: "768×1344 · 9:16" },
    { value: "640x352", label: "640×352 · 16:9 fast" },
    { value: "352x640", label: "352×640 · 9:16 fast" },
    { value: "custom", label: t("settings.resolutionCustom") },
  ];
  const steps = [
    { value: "", label: t("settings.stepsDefault") },
    { value: "fast", label: t("settings.steps4") },
    { value: "balanced", label: t("settings.steps6") },
    { value: "quality", label: t("settings.steps8") },
  ];
  if (profile && !steps.some((option) => option.value === profile)) {
    steps.push({ value: profile, label: profile });
  }

  $("shotSettings").innerHTML = `
    <div class="setting"><span>${esc(t("settings.route"))}</span><select id="settingMode">${settingsOptions(modes, mode)}</select></div>
    <div class="setting"><span>${esc(t("shot.template"))}</span>
      <div class="setting-control">
        <input id="settingTemplate" type="text" list="templatePresets" value="${esc(template)}" placeholder="h3_c_t2va768">
        <datalist id="templatePresets">
          <option value="h3_c_t2va768"></option>
          <option value="h3_c_ref2va768"></option>
        </datalist>
      </div>
    </div>
    <div class="setting"><span>${esc(t("settings.aspect"))}</span>
      <div class="setting-stack">
        <select id="settingResolution">${settingsOptions(resolutions, customResolution ? "custom" : resolution)}</select>
        <input id="settingResolutionCustom" type="text" class="${customResolution ? "" : "hidden"}" value="${customResolution ? esc(resolution) : ""}" placeholder="${esc(t("settings.resolutionPlaceholder"))}">
      </div>
    </div>
    <div class="setting"><span>${esc(t("settings.frames"))}</span>
      <div class="setting-stack">
        <input id="settingLength" type="number" min="1" max="1000" step="1" list="framePresets" value="${length}">
        <datalist id="framePresets">
          <option value="124" label="5s"></option>
          <option value="244" label="10s"></option>
          <option value="362" label="15s"></option>
        </datalist>
        <small class="muted">${esc(t("settings.framesHint"))}</small>
      </div>
    </div>
    <div class="setting"><span>${esc(t("settings.seed"))}</span>
      <div class="setting-control">
        <input id="settingSeed" type="number" step="1" value="${esc(seed)}" placeholder="${esc(t("settings.seedKeep"))}">
        <button id="settingRandomSeed" class="mini-btn" type="button">${esc(t("settings.randomSeed"))}</button>
      </div>
    </div>
    <div class="setting setting-steps">
      <span>${esc(t("settings.steps"))}</span>
      <div class="setting-stack">
        <div class="step-picker" id="settingSteps">
          ${steps.map((option) => `<button type="button" class="step-chip ${!customSteps && option.value === profile ? "active" : ""}" data-step-profile="${esc(option.value)}">${esc(option.label)}</button>`).join("")}
          <input id="settingStepsCustom" class="step-input" type="number" min="1" max="200" step="1" value="${customSteps ?? ""}" placeholder="${esc(t("settings.stepsCustom"))}">
        </div>
        <small class="muted">${esc(t("settings.stepsHint"))}</small>
        <input id="settingProfile" type="hidden" value="${esc(profile)}">
      </div>
    </div>
    <div class="setting"><span>${esc(t("settings.refs"))}</span>
      <div class="setting-control">
        <b>${refs}</b>
        <button id="settingEditRefs" class="mini-btn" type="button">${esc(t("settings.chooseRefs"))}</button>
      </div>
    </div>
    <div class="setting"><span>${esc(t("settings.previz"))}</span><b>${esc(shot.previz_shot || "—")}</b></div>
    <div class="setting"><span>${esc(t("settings.prompt"))}</span><b>${esc(shot.prompt || "—")}</b></div>
    <div class="setting-actions">
      <button id="applyShotSettings" class="ghost" type="button">${esc(t("settings.apply"))}</button>
      <span id="settingsState" class="muted small"></span>
    </div>`;
}

function randomizeSettingSeed() {
  const input = $("settingSeed");
  if (input) input.value = Math.floor(Math.random() * 2_000_000_000) + 1;
}

async function applyTaskSettings() {
  if (!state.project || !state.show || !state.shot) {
    toast(t("toast.selectShot"), "error");
    return;
  }
  const seedText = $("settingSeed")?.value.trim();
  const resolutionSelect = $("settingResolution")?.value || "";
  const resolution = resolutionSelect === "custom"
    ? ($("settingResolutionCustom")?.value.trim() || "")
    : resolutionSelect;
  if (!/^\d{2,5}x\d{2,5}$/.test(resolution)) {
    toast(t("settings.badResolution"), "error");
    return;
  }
  const stepsText = $("settingStepsCustom")?.value.trim();
  let customSteps = null;
  if (stepsText) {
    customSteps = Number(stepsText);
    if (!Number.isInteger(customSteps) || customSteps < 1 || customSteps > 200) {
      toast(t("settings.badSteps"), "error");
      return;
    }
  }
  const frames = Number($("settingLength")?.value);
  if (!Number.isInteger(frames) || frames < 1 || frames > 1000) {
    toast(t("settings.badFrames"), "error");
    return;
  }
  const template = $("settingTemplate")?.value.trim() || "";
  if (!template) {
    toast(t("settings.badTemplate"), "error");
    return;
  }
  const body = {
    project: state.project.path,
    show: state.show.path,
    shot_id: state.shot.id,
    mode: $("settingMode")?.value,
    template,
    resolution,
    length: frames,
    profile: $("settingProfile")?.value || "",
  };
  if (customSteps) {
    body.steps = customSteps;
    body.profile = customSteps <= 4 ? "fast" : customSteps <= 6 ? "balanced" : "quality";
  } else {
    body.steps = null;
  }
  if (seedText) body.seed = Number(seedText);
  const button = $("applyShotSettings");
  if (button) button.disabled = true;
  try {
    const data = await api("/api/shot/update", { method: "POST", body: JSON.stringify(body) });
    state.show = data.show;
    const updated = (state.show.shots || []).find((shot) => shot.id === state.shot.id);
    if (updated) state.shot = updated;
    renderSettings(state.shot);
    renderBoard();
    toast(t("settings.saved"), "ok");
  } catch (error) {
    toast(error.message, "error");
    if (button) button.disabled = false;
  }
}

function openShotSettingsModal(options = {}) {
  if (!state.project || !state.show || !state.shot) {
    toast(t("toast.selectShot"), "error");
    return;
  }
  const shot = state.shot;
  $("editShotMode").value = String(shot.mode || "t2v").toLowerCase();
  $("editShotResolution").value = shot.resolution || "1344x768";
  $("editShotLength").value = String(shot.length || 124);
  $("editShotSeed").value = shot.seed ?? "";
  $("editShotTemplate").value = shot.template || "";
  $("editShotProfile").value = shot.profile || "";
  const selected = new Set(shot.ref_images || []);
  const refs = state.project.refs || [];
  $("editShotRefs").innerHTML = refs.length
    ? refs.map((ref) => `
        <label class="ref-check">
          <input type="checkbox" value="${esc(ref)}" ${selected.has(ref) ? "checked" : ""}>
          <img src="${mediaUrl(state.project.path.replace(/[\\/]+$/, "") + "/" + ref)}" alt="">
          <span>${esc(ref.replace(/^refs\//, ""))}</span>
        </label>`).join("")
    : `<div class="muted small agent-empty">${esc(t("shot.noRefs"))}</div>`;
  $("shotSettingsMsg").textContent = "";
  $("shotSettingsModal").hidden = false;
  if (options.focus === "refs") {
    setTimeout(() => {
      const grid = $("editShotRefs");
      if (!grid) return;
      grid.scrollIntoView({ block: "center", behavior: "smooth" });
      grid.classList.add("flash");
      setTimeout(() => grid.classList.remove("flash"), 1400);
    }, 40);
  }
}

async function saveShotSettings() {
  if (!state.project || !state.show || !state.shot) return;
  const refs = Array.from($("editShotRefs").querySelectorAll("input[type=checkbox]:checked"))
    .map((input) => input.value);
  $("saveShotSettings").disabled = true;
  try {
    const data = await api("/api/shot/update", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        show: state.show.path,
        shot_id: state.shot.id,
        mode: $("editShotMode").value,
        template: $("editShotTemplate").value.trim(),
        resolution: $("editShotResolution").value,
        length: Number($("editShotLength").value),
        seed: Number($("editShotSeed").value),
        profile: $("editShotProfile").value.trim(),
        ref_images: refs,
      }),
    });
    state.show = data.show;
    $("shotSettingsModal").hidden = true;
    await selectShot(state.shot.id);
    switchTab("job");
    toast(t("shot.saved"), "ok");
  } catch (error) {
    $("shotSettingsMsg").textContent = error.message;
  } finally {
    $("saveShotSettings").disabled = false;
  }
}

function renderAssets(shot) {
  const assets = shot?.assets || {};
  const refs = assets.ref_images || [];
  const takes = Array.isArray(shot?.takes) ? shot.takes : [];
  const sections = [];

  if (takes.length) {
    sections.push(`
      <div class="asset-section">
        <h3>${esc(t("take.title"))}<span class="asset-section-count">${takes.length}</span></h3>
        <div class="asset-media-grid">
          ${takes.map((take, index) => `
            <button class="asset-media-card ${take.accepted ? "accepted" : ""}" data-asset-take="${esc(take.id)}" title="${esc(takeLabel(take, index))}">
              <div class="asset-media-thumb">
                ${take.contact ? `<img src="${mediaUrl(take.contact)}" alt="" loading="lazy">` : `<span class="asset-media-placeholder">TAKE</span>`}
                ${take.accepted ? `<span class="badge success">${esc(t("take.accepted"))}</span>` : ""}
                ${take.output ? `<span class="asset-play">▶</span>` : ""}
              </div>
              <div class="asset-media-body">
                <b>${esc(takeLabel(take, index))}</b>
                <span>${esc([take.profile, take.seed != null ? `seed ${take.seed}` : ""].filter(Boolean).join(" · "))}</span>
              </div>
            </button>`).join("")}
        </div>
      </div>`);
  } else if (shot?.output) {
    sections.push(`
      <div class="asset-section">
        <h3>${esc(t("assets.output"))}</h3>
        <div class="asset-media-grid">
          <button class="asset-media-card" data-preview-current="1" title="${esc(t("assets.output"))}">
            <div class="asset-media-thumb">
              ${shot.thumbnail ? `<img src="${mediaUrl(shot.thumbnail)}" alt="" loading="lazy">` : `<span class="asset-media-placeholder">VIDEO</span>`}
              <span class="asset-play">▶</span>
            </div>
            <div class="asset-media-body"><b>${esc(t("assets.output"))}</b><span>${esc(shot.resolution || "")}</span></div>
          </button>
        </div>
      </div>`);
  }

  if (refs.length) {
    sections.push(`
      <div class="asset-section">
        <h3>${esc(t("assets.refs"))}<span class="asset-section-count">${refs.length}</span></h3>
        <div class="asset-media-grid">
          ${refs.map((path) => `
            <a class="asset-media-card" href="${mediaUrl(path)}" target="_blank" rel="noreferrer" title="${esc(String(path).split(/[\\/]/).pop())}">
              <div class="asset-media-thumb square"><img src="${mediaUrl(path)}" alt="" loading="lazy"></div>
              <div class="asset-media-body"><b>${esc(String(path).split(/[\\/]/).pop())}</b><span>${esc(t("assets.reference"))}</span></div>
            </a>`).join("")}
        </div>
      </div>`);
  }

  if (assets.previz_contact) {
    sections.push(`
      <div class="asset-section">
        <h3>${esc(t("assets.previzContact"))}</h3>
        <a class="asset-media-card wide" href="${mediaUrl(assets.previz_contact)}" target="_blank" rel="noreferrer">
          <div class="asset-media-thumb wide"><img src="${mediaUrl(assets.previz_contact)}" alt="" loading="lazy"></div>
          <div class="asset-media-body"><b>${esc(t("assets.previzContact"))}</b><span>${esc(t("assets.projectLevel"))}</span></div>
        </a>
      </div>`);
  }
  if (assets.previz_video) {
    sections.push(`
      <div class="asset-section">
        <h3>${esc(t("assets.previzVideo"))}</h3>
        <video class="asset-previz-video" controls playsinline preload="metadata" src="${mediaUrl(assets.previz_video)}"></video>
      </div>`);
  }
  $("assetGrid").innerHTML = sections.length
    ? sections.join("")
    : `<div class="preview-empty">${esc(t("assets.empty"))}</div>`;
}

function takeLabel(take, index) {
  return take?.label || t("take.index", { n: index + 1 });
}

function takeThumb(take) {
  const image = take?.contact || take?.thumbnail || "";
  if (image) return `<img src="${mediaUrl(image)}" alt="">`;
  return `<div class="take-placeholder">TAKE</div>`;
}

function renderTakes(shot = state.shot) {
  const section = $("takeSection");
  if (!section) return;
  const takes = Array.isArray(shot?.takes) ? shot.takes : [];
  const ids = new Set(takes.map((take) => take.id));
  for (const id of Array.from(state.takeSelection)) {
    if (!ids.has(id)) state.takeSelection.delete(id);
  }
  section.hidden = false;
  $("takeCount").textContent = t("take.count", { n: takes.length });
  if (!takes.length) {
    $("takeStrip").innerHTML = `<div class="take-empty">${esc(t("take.empty"))}</div>`;
    $("compareTakesBtn").disabled = true;
    $("compareTakesBtn").textContent = t("take.compare");
    return;
  }
  $("takeStrip").innerHTML = takes.map((take, index) => {
    const accepted = Boolean(take.accepted);
    const selected = state.takeSelection.has(take.id);
    const meta = [
      take.profile || "",
      take.resolution || "",
      take.seed != null ? `seed ${take.seed}` : "",
    ].filter(Boolean).join(" · ");
    return `
      <article class="take-card ${accepted ? "accepted" : ""} ${selected ? "selected" : ""}" data-take-card="${esc(take.id)}">
        <button class="take-thumb" data-take-preview="${esc(take.id)}" title="${esc(takeLabel(take, index))}">
          ${takeThumb(take)}
        </button>
        <div class="take-body">
          <div class="take-row-head">
            <b>${esc(takeLabel(take, index))}</b>
            ${accepted ? `<span class="badge success">${esc(t("take.accepted"))}</span>` : ""}
          </div>
          <div class="take-meta">
            <span>${esc(meta || "—")}</span>
            <span>${take.elapsed_seconds ? esc(formatClock(take.elapsed_seconds)) : ""}</span>
          </div>
          <div class="take-actions">
            <button class="mini-btn" data-take-accept="${esc(take.id)}" data-take-on="${accepted ? "0" : "1"}">
              ${esc(accepted ? t("take.unaccept") : t("take.accept"))}
            </button>
            <button class="mini-btn" data-take-rerun="${esc(take.id)}">${esc(t("take.rerun"))}</button>
            <label class="take-compare-check" title="${esc(t("take.compare"))}">
              <input type="checkbox" data-take-compare="${esc(take.id)}" ${selected ? "checked" : ""}>
              <span>${esc(t("take.compareShort"))}</span>
            </label>
            <button class="mini-btn danger" data-take-delete="${esc(take.id)}">${esc(t("take.delete"))}</button>
          </div>
        </div>
      </article>`;
  }).join("");
  const selectedCount = state.takeSelection.size;
  $("compareTakesBtn").disabled = selectedCount < 2 || selectedCount > 4;
  $("compareTakesBtn").textContent = selectedCount
    ? `${t("take.compare")} (${selectedCount})`
    : t("take.compare");
}

async function refreshTakes() {
  if (!state.project) return;
  try {
    const data = await api("/api/takes?project=" + encodeURIComponent(state.project.path));
    const shots = data?.takes?.shots || {};
    for (const shot of state.show?.shots || []) {
      shot.takes = Array.isArray(shots[shot.id]) ? shots[shot.id] : [];
    }
    if (state.shot) {
      const updated = (state.show?.shots || []).find((shot) => shot.id === state.shot.id);
      if (updated) state.shot = updated;
    }
    renderTakes(state.shot);
    renderBoard();
    if (state.shot) renderAssets(state.shot);
    if (!$("takeCompareModal").hidden) renderTakeCompare();
  } catch (error) {
    // Takes are a product layer; a refresh failure should not break the job panel.
  }
}

async function toggleTakeAccept(takeId, accepted) {
  if (!state.project || !state.shot) return;
  try {
    const data = await api("/api/take/accept", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        shot_id: state.shot.id,
        take_id: takeId,
        accepted,
      }),
    });
    state.shot.takes = data.takes || [];
    const listed = (state.show?.shots || []).find((shot) => shot.id === state.shot.id);
    if (listed) listed.takes = state.shot.takes;
    const acceptedTake = state.shot.takes.find((take) => take && take.accepted);
    if (acceptedTake) {
      state.shot.output = acceptedTake.output || state.shot.output;
      state.shot.thumbnail = acceptedTake.contact || state.shot.thumbnail;
      renderPreview(state.shot);
    }
    renderTakes(state.shot);
    renderBoard();
    if (state.shot) renderAssets(state.shot);
    if (!$("takeCompareModal").hidden) renderTakeCompare();
    toast(accepted ? t("take.acceptedToast") : t("take.unacceptedToast"), "ok");
  } catch (error) {
    toast(error.message, "error");
  }
}

async function rerunTake(takeId) {
  if (!state.project || !state.shot) return;
  try {
    const data = await api("/api/take/rerun", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        shot_id: state.shot.id,
        take_id: takeId,
      }),
    });
    state.jobId = data.job.id;
    renderJob(data.job);
    $("takeCompareModal").hidden = true;
    switchTab("job");
    toast(t("take.rerunStarted"), "ok");
    pollJob();
    refreshProjectProgress();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function chainNextShot() {
  if (!state.project || !state.show || !state.shot) {
    toast(t("toast.selectShot"), "error");
    return;
  }
  const takes = Array.isArray(state.shot.takes) ? state.shot.takes : [];
  const source = takes.find((take) => take.accepted) || takes[takes.length - 1] || null;
  const button = $("chainNextBtn");
  button.disabled = true;
  toast(t("take.chainBusy"));
  try {
    const data = await api("/api/shot/chain", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        show: state.show.path,
        shot_id: state.shot.id,
        take_id: source?.id || "",
      }),
    });
    state.show = data.show;
    await selectShot(data.shot_id);
    switchTab("prompt");
    renderBoard();
    toast(t("take.chainStarted", { shot: data.shot_id }), "ok");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
}


function toggleTakeCompare(takeId, checked) {
  if (checked) {
    if (state.takeSelection.size >= 4) {
      toast(t("take.tooMany"), "error");
      return false;
    }
    state.takeSelection.add(takeId);
  } else {
    state.takeSelection.delete(takeId);
  }
  renderTakes(state.shot);
  return true;
}

function openDeleteTake(takeId) {
  if (!state.project || !state.shot) return;
  state.deleteTakeId = takeId;
  state.deleteTakeShot = state.shot.id;
  $("deleteTakeFile").checked = false;
  $("deleteTakeModal").hidden = false;
}

function closeDeleteTake() {
  state.deleteTakeId = null;
  state.deleteTakeShot = null;
  $("deleteTakeModal").hidden = true;
}

async function confirmDeleteTake() {
  const takeId = state.deleteTakeId;
  const shotId = state.deleteTakeShot;
  if (!takeId || !state.project) return;
  const button = $("confirmDeleteTake");
  button.disabled = true;
  try {
    await api("/api/take/delete", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        shot_id: shotId,
        take_id: takeId,
        delete_file: Boolean($("deleteTakeFile").checked),
      }),
    });
    closeDeleteTake();
    $("takeCompareModal").hidden = true;
    const showName = String(state.show?.path || "").split(/[\\/]/).pop();
    if (showName) await openShow(showName);
    else await refreshTakes();
    toast(t("take.deleted"), "ok");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
}


function renderTakeCompare() {
  const takes = Array.isArray(state.shot?.takes) ? state.shot.takes : [];
  const chosen = takes
    .map((take, index) => ({ take, index }))
    .filter(({ take }) => state.takeSelection.has(take.id))
    .slice(0, 4);
  $("takeCompareGrid").innerHTML = chosen.map(({ take, index }) => `
    <article class="take-compare-item ${take.accepted ? "accepted" : ""}">
      <header>
        <b>${esc(takeLabel(take, index))}</b>
        <span>${esc([take.profile, take.resolution, take.seed != null ? `seed ${take.seed}` : ""].filter(Boolean).join(" · "))}</span>
        ${take.accepted ? `<span class="badge success">${esc(t("take.accepted"))}</span>` : ""}
      </header>
      ${take.output
        ? `<video src="${mediaUrl(take.output)}" controls playsinline preload="metadata"></video>`
        : `<div class="take-empty">${esc(t("job.previewEmpty"))}</div>`}
      <footer>
        <button class="mini-btn" data-take-accept="${esc(take.id)}" data-take-on="${take.accepted ? "0" : "1"}">
          ${esc(take.accepted ? t("take.unaccept") : t("take.accept"))}
        </button>
        <button class="mini-btn" data-take-rerun="${esc(take.id)}">${esc(t("take.rerun"))}</button>
        <button class="mini-btn danger" data-take-delete="${esc(take.id)}">${esc(t("take.delete"))}</button>
      </footer>
    </article>`).join("");
}

function openTakeCompare() {
  if (state.takeSelection.size < 2) {
    toast(t("take.needTwo"), "error");
    return;
  }
  $("takeCompareModal").hidden = false;
  renderTakeCompare();
}

function renderPreview(shot, job = null) {
  const output = (job && job.output) || shot?.output;
  const contact = (job && job.contact) || shot?.assets?.previz_contact || shot?.thumbnail;
  if (!output) {
    $("previewWrap").hidden = true;
    $("previewEmpty").hidden = false;
    return;
  }
  if ($("video").dataset.path !== output) {
    $("video").dataset.path = output;
    $("video").src = mediaUrl(output);
  }
  $("video").hidden = false;
  $("downloadLink").href = mediaUrl(output);
  $("downloadLink").download = String(output).split(/[\\/]/).pop();
  $("downloadLink").hidden = false;
  if (contact) {
    $("contact").src = mediaUrl(contact);
    $("contact").hidden = false;
  } else {
    $("contact").hidden = true;
  }
  $("previewWrap").hidden = false;
  $("previewEmpty").hidden = true;
}

function renderFieldChips(text) {
  const pattern = /^(subject_definitions|summary|retention_analysis|detailed_description|overall_soundscape|non_diegetic_music):/gm;
  const chips = [];
  let match;
  while ((match = pattern.exec(text)) !== null) {
    chips.push(`<button class="field-chip" data-index="${match.index}">${match[1]}</button>`);
  }
  $("fieldChips").innerHTML = chips.join("");
}

async function loadPrompt(relative) {
  if (!state.project || !relative) return;
  const absolute = state.project.path.replace(/[\\/]+$/, "") + "/" + relative;
  const data = await api("/api/prompt?path=" + encodeURIComponent(absolute));
  state.promptRel = relative;
  state.promptAbs = data.path;
  $("promptText").value = data.text;
  $("promptFile").textContent = relative;
  renderPromptCount();
  setSaveState("prompt.loaded");
  renderFieldChips(data.text);
}

async function savePrompt() {
  if (!state.promptAbs) throw new Error(t("prompt.noFile"));
  const data = await api("/api/prompt", {
    method: "POST",
    body: JSON.stringify({ path: state.promptAbs, text: $("promptText").value }),
  });
  setSaveState("prompt.saved", new Date().toLocaleTimeString());
  return data;
}

async function selectShot(id, options = {}) {
  if (!state.show) return;
  const shot = state.show.shots.find((item) => item.id === id);
  if (!shot) return;
  state.shot = shot;
  $("inspectorEmpty").hidden = true;
  $("inspectorBody").hidden = false;
  $("shotEyebrow").textContent = `${modeLabel(shot.mode)} · ${shot.template || ""}`.trim();
  $("shotTitle").textContent = shot.id;
  const status = normalizeStatus(shot.status);
  $("shotStatus").textContent = statusLabel(shot.status);
  $("shotStatus").className = "badge " + status;
  renderSettings(shot);
  renderAssets(shot);
  renderTakes(shot);
  const latest = latestShotJobs(state.project).get(shot.id) || null;
  const current = state.currentJob && state.currentJob.meta && state.currentJob.meta.shot_id === shot.id
    ? state.currentJob : latest;
  state.currentJob = current;
  renderPreview(shot, current);
  const hasOutput = Boolean((current && current.output) || shot.output);
  if (options.play && hasOutput) {
    $("video").play().catch(() => {});
  }
  if (current) {
    renderJob(current, { notify: false });
    if (isActiveJob(current)) {
      const live = normalizeStatus(current.state);
      shot.status = live;
      $("shotStatus").textContent = statusLabel(live);
      $("shotStatus").className = "badge " + live;
      state.jobId = current.id;
      pollJob();
    } else {
      state.jobId = null;
      state.polling = false;
    }
  } else {
    state.jobId = null;
    state.polling = false;
    renderJobProgress(null);
    updateJobNameRow(null);
    $("cancelJobBtn").hidden = true;
    $("retryFastBtn").hidden = true;
    $("runBtn").disabled = false;
    $("rerunBtn").disabled = false;
  }
  renderBoard();
  if (window.innerWidth <= 1080) $("inspector").classList.add("open");
  if (shot.prompt) await loadPrompt(shot.prompt);
  switchTab(options.play && hasOutput ? "job" : current && isActiveJob(current) ? "job" : "prompt");
}

function switchTab(name) {
  $("tabs").querySelectorAll("button").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === name);
  });
  ["prompt", "assets", "job"].forEach((tab) => {
    $("tab-" + tab).hidden = tab !== name;
  });
}

function setJobBadge(stateName) {
  if (!stateName) {
    $("jobState").textContent = t("job.idle");
    $("jobState").className = "badge idle";
    return;
  }
  const status = normalizeStatus(stateName);
  $("jobState").textContent = statusLabel(stateName);
  $("jobState").className = "badge " + status;
}

function renderJobProgress(job) {
  const box = $("jobProgress");
  if (!box) return;
  if (!job) {
    box.hidden = true;
    return;
  }
  const status = normalizeStatus(job.state);
  const elapsed = Number(job.elapsed_seconds || 0);
  const track = $("jobProgressTrack");
  const bar = $("jobProgressBar");
  track.classList.remove("indeterminate");
  bar.classList.remove("failed");
  if (!status || status === "idle") {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  let percent = 0;
  let text = "";
  let eta = "";
  if (status === "success") {
    percent = 100;
    text = t("job.doneAt", { time: formatClock(elapsed) });
  } else if (status === "failed") {
    percent = 100;
    bar.classList.add("failed");
    text = job.error ? `${statusLabel(job.state)} · ${String(job.error).slice(0, 80)}` : statusLabel(job.state);
  } else if (status === "cancelled" || status === "interrupted") {
    percent = 100;
    text = job.error ? `${statusLabel(job.state)} · ${String(job.error).slice(0, 80)}` : statusLabel(job.state);
  } else if (status === "queued" || status === "submitting") {
    track.classList.add("indeterminate");
    text = t("job.queuedWait");
  } else {
    const expected = expectedShotSeconds(job.meta?.project || "");
    percent = Math.min(95, Math.max(3, (elapsed / expected) * 100));
    text = t("job.generating", { time: formatClock(elapsed) });
    const left = Math.max(0, expected - elapsed);
    if (left > 0) eta = t("job.eta", { n: formatMinutes(left) });
    else eta = t("job.almostDone");
  }
  bar.style.width = `${percent}%`;
  $("jobProgressText").textContent = text;
  $("jobEta").textContent = eta;
}

function renderJob(job, options = {}) {
  const notify = options.notify !== false;
  if (job.meta?.project && state.project && normalizePath(job.meta.project) !== normalizePath(state.project.path)) return;
  if (job.meta?.shot_id && state.shot && String(job.meta.shot_id) !== String(state.shot.id)) return;
  state.currentJob = job;
  updateJobNameRow(job);
  setJobBadge(job.state);
  const status = normalizeStatus(job.state);
  const finished = isTerminalJob(job);
  const active = isActiveJob(job);
  $("runBtn").disabled = active;
  $("rerunBtn").disabled = active;
  $("cancelJobBtn").hidden = !active;
  $("cancelJobBtn").disabled = false;
  $("retryFastBtn").hidden = !(finished && ["failed", "cancelled", "interrupted"].includes(status));
  $("retryFastBtn").disabled = false;
  renderJobProgress(job);
  $("jobElapsed").textContent = job.elapsed_seconds
    ? t("job.elapsed", { n: Math.round(job.elapsed_seconds) })
    : "";
  $("jobInfo").textContent = [job.prompt_id, statusLabel(job.state)].filter(Boolean).join(" · ");
  const log = Array.isArray(job.log) ? job.log.slice(-6) : [];
  $("jobLog").innerHTML = log.map((entry) =>
    `${esc(new Date(entry.at).toLocaleTimeString())} · ${esc(statusLabel(entry.state))}`
  ).join("<br>");
  const jobShot = job.meta?.shot_id;
  const jobProject = job.meta?.project;
  const forSelectedShot = (!jobProject || !state.project || normalizePath(jobProject) === normalizePath(state.project.path))
    && (!jobShot || !state.shot || String(jobShot) === String(state.shot.id));
  if (status === "success" && job.output && state.shot && forSelectedShot) {
    const acceptedTake = (state.shot.takes || []).find((take) => take && take.accepted);
    state.shot.status = "success";
    if (!acceptedTake) {
      state.shot.output = job.output;
      if (job.contact) state.shot.thumbnail = job.contact;
    }
    renderBoard();
    renderPreview(state.shot, job);
    $("shotStatus").textContent = statusLabel("success");
    $("shotStatus").className = "badge success";
    if (notify) {
      toast(acceptedTake ? t("job.newTakeReady") : t("toast.outputReady"), "ok");
      if (state.view === "project") loadProjectView();
    }
    refreshTakes();
  }
  if (notify && forSelectedShot) {
    if (status === "failed") {
      toast(job.error || t("toast.failed"), "error");
    } else if (status === "cancelled") {
      toast(job.error || t("job.cancelled"), "error");
    } else if (status === "interrupted") {
      toast(job.error || t("status.interrupted"), "error");
    }
  }
}

async function pollJob() {
  if (!state.jobId || state.polling) return;
  state.polling = true;
  try {
    const data = await api("/api/job?id=" + encodeURIComponent(state.jobId));
    state.pollFailures = 0;
    renderJob(data.job);
    if (!isTerminalJob(data.job)) {
      setTimeout(() => { state.polling = false; pollJob(); }, 2000);
    } else {
      state.polling = false;
      state.jobId = null;
      loadJobs();
      refreshProjectProgress();
    }
  } catch (error) {
    state.polling = false;
    state.pollFailures += 1;
    if (state.pollFailures < 3) {
      setTimeout(() => pollJob(), 2000 * state.pollFailures);
    } else {
      state.pollFailures = 0;
      toast(error.message, "error");
    }
  }
}

async function run() {
  if (!state.project || !state.show || !state.shot) {
    toast(t("toast.selectShot"), "error");
    return;
  }
  try {
    $("runBtn").disabled = true;
    $("rerunBtn").disabled = true;
    $("previewWrap").hidden = true;
    $("previewEmpty").hidden = false;
    setJobBadge("submitting");
    await savePrompt();
    const data = await api("/api/run", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        show: state.show.path,
        shot_id: state.shot.id,
        prompt: state.promptRel,
      }),
    });
    state.jobId = data.job.id;
    if (data.project_status && state.project) {
      state.project.status = data.project_status;
      const listed = state.projects.find((item) => item.path === state.project.path);
      if (listed) listed.status = data.project_status;
      renderProjectHeader();
      renderProjects();
    }
    renderJob(data.job);
    switchTab("job");
    pollJob();
    refreshProjectProgress();
  } catch (error) {
    $("runBtn").disabled = false;
    $("rerunBtn").disabled = false;
    toast(error.message, "error");
  }
}

async function rerun() {
  if (!state.project || !state.show || !state.shot) {
    toast(t("toast.selectShot"), "error");
    return;
  }
  if (state.polling || (state.currentJob && isActiveJob(state.currentJob))) {
    toast(t("job.rerunBusy"), "error");
    return;
  }
  const previousSeed = Number(state.shot.seed) || 0;
  let nextSeed = Math.floor(Math.random() * 2_000_000_000) + 1;
  if (nextSeed === previousSeed) nextSeed += 1;
  try {
    $("rerunBtn").disabled = true;
    const data = await api("/api/shot/update", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        show: state.show.path,
        shot_id: state.shot.id,
        seed: nextSeed,
      }),
    });
    state.show = data.show;
    const updated = (state.show.shots || []).find((shot) => shot.id === state.shot.id);
    if (updated) state.shot = updated;
    renderSettings(state.shot);
    renderBoard();
    toast(t("job.rerunStarted", { seed: nextSeed }), "ok");
    await run();
  } catch (error) {
    $("rerunBtn").disabled = false;
    toast(error.message, "error");
  }
}

async function cancelJob() {
  const job = state.currentJob;
  if (!job || !isActiveJob(job)) return;
  const button = $("cancelJobBtn");
  const original = button.textContent;
  button.disabled = true;
  button.textContent = t("job.cancelling");
  try {
    const data = await api("/api/job/cancel", {
      method: "POST",
      body: JSON.stringify({ id: job.id }),
    });
    renderJob(data.job);
    state.jobId = null;
    toast(data.warning || t("job.cancelled"), data.warning ? "error" : "ok");
    loadJobs();
    refreshProjectProgress();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

async function retryFast() {
  const job = state.currentJob;
  if (!job || !isTerminalJob(job)) return;
  const button = $("retryFastBtn");
  button.disabled = true;
  try {
    const data = await api("/api/job/retry", {
      method: "POST",
      body: JSON.stringify({ id: job.id, profile: "fast" }),
    });
    state.jobId = data.job.id;
    renderJob(data.job);
    switchTab("job");
    toast(t("job.retryStarted"), "ok");
    pollJob();
    refreshProjectProgress();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function openJob(jobId) {
  const job = state.jobs.find((item) => item.id === jobId);
  if (!job) return;
  const meta = job.meta || {};
  if (!meta.project) return;
  try {
    await openProject(String(meta.project));
    const showName = String(meta.show || "").split(/[\\/]/).pop();
    if (showName) await openShow(showName);
    if (meta.shot_id) await selectShot(meta.shot_id);
    state.jobId = job.id;
    renderJob(job);
    renderJobs();
    switchTab("job");
  } catch (error) {
    toast(error.message, "error");
  }
}

async function loadProjects(options = {}) {
  try {
    const data = await api("/api/projects");
    state.projects = data.projects || [];
    renderProjects();
    const requested = new URLSearchParams(window.location.search).get("project")
      || localStorage.getItem("h3-studio-project");
    const target = options.project
      || state.projects.find((project) => project.name === requested)?.path
      || state.projects[0]?.path;
    if (target) {
      await openProject(target, { show: options.show });
    } else {
      state.projectView = null;
      state.assetId = null;
      document.body.classList.remove("project-view");
      $("projectOverview").hidden = true;
      $("filterChips").hidden = false;
      $("shotCount").hidden = false;
      $("agentBtn").disabled = true;
      $("editProjectBtn").disabled = true;
      renderProjectHeader();
      $("boardEmpty").hidden = false;
      showInspectorEmpty();
    }
  } catch (error) {
    toast(error.message, "error");
  }
}

function openProjectMetaModal() {
  if (!state.project) {
    toast(t("toast.selectFirst"), "error");
    return;
  }
  $("projectTitleInput").value = state.project.title || state.project.name;
  $("projectDescriptionInput").value = state.project.description || "";
  $("projectMetaMsg").textContent = "";
  $("projectMetaModal").hidden = false;
  $("projectTitleInput").focus();
}

async function saveProjectMeta() {
  if (!state.project) return;
  const title = $("projectTitleInput").value.trim();
  const description = $("projectDescriptionInput").value.trim();
  $("saveProjectMeta").disabled = true;
  try {
    const data = await api("/api/project/meta", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        title,
        description,
      }),
    });
    state.project = { ...state.project, ...data.project };
    const listed = state.projects.find((item) => item.path === state.project.path);
    if (listed) {
      listed.title = data.project.title;
      listed.description = data.project.description;
    }
    if (state.projectView) {
      state.projectView.title = data.project.title;
      state.projectView.description = data.project.description;
      state.projectView.brief = data.project.description || state.projectView.brief;
    }
    $("projectMetaModal").hidden = true;
    renderProjects();
    renderProjectHeader();
    if (state.view === "project" && state.projectView) renderProjectOverview();
    toast(t("project.saved"), "ok");
  } catch (error) {
    $("projectMetaMsg").textContent = error.message;
  } finally {
    $("saveProjectMeta").disabled = false;
  }
}

function openNewProjectModal() {
  $("newProjectTitle").value = "";
  $("newProjectDescription").value = "";
  $("newProjectIdea").value = "";
  $("newProjectDuration").value = "5";
  $("newProjectAspect").value = "16:9";
  $("newProjectQuality").value = "standard";
  if ($("newProjectRefs")) $("newProjectRefs").value = "";
  if ($("newProjectPreviz")) $("newProjectPreviz").value = "";
  $("modalMsg").textContent = "";
  $("modal").hidden = false;
  $("newProjectTitle").focus();
}

async function createProject() {
  const title = $("newProjectTitle").value.trim();
  const description = $("newProjectDescription").value.trim();
  const idea = $("newProjectIdea").value.trim();
  if (!title) {
    $("modalMsg").textContent = t("toast.needTitle");
    return;
  }
  if (!idea) {
    $("modalMsg").textContent = t("toast.needIdea");
    return;
  }
  $("createProject").disabled = true;
  try {
    const files = [
      ...Array.from($("newProjectRefs")?.files || []),
      ...Array.from($("newProjectPreviz")?.files || []),
    ];
    const data = await api("/api/project/draft", {
      method: "POST",
      body: JSON.stringify({
        title,
        description,
        idea,
        duration_s: Number($("newProjectDuration").value),
        aspect: $("newProjectAspect").value,
        quality: $("newProjectQuality").value,
      }),
    });
    let uploadError = null;
    if (files.length) {
      try {
        await uploadNewProjectAssets(data.project.path, data.project.default_show, files);
      } catch (error) {
        uploadError = error;
      }
    }
    $("modal").hidden = true;
    state.view = "project";
    localStorage.setItem("h3-studio-view", state.view);
    await loadProjects({ project: data.project.path });
    toast(uploadError ? t("upload.failed", { msg: uploadError.message }) : t("toast.draftCreated"), uploadError ? "error" : "ok");
  } catch (error) {
    $("modalMsg").textContent = error.message;
  } finally {
    $("createProject").disabled = false;
  }
}

function uploadKind(file) {
  const name = String(file?.name || "").toLowerCase();
  if (/\.(png|jpe?g|webp)$/.test(name)) return "ref";
  if (/\.(mp4|mov|webm|m4v)$/.test(name)) return "previz";
  if (/\.json$/.test(name)) return "previz_manifest";
  return "";
}

async function uploadAssetFile(projectPath, file, kind) {
  const url = "/api/upload?project=" + encodeURIComponent(projectPath)
    + "&kind=" + encodeURIComponent(kind)
    + "&name=" + encodeURIComponent(file.name);
  const response = await fetch(url, { method: "POST", body: file });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(t("error.badResponse", { status: response.status }));
  }
  if (!response.ok || data.ok === false) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

async function attachUploads(projectPath, showPath, shotId, files, existing = {}) {
  const refs = [...(existing.ref_images || [])];
  let previzManifest = existing.previz_manifest || "";
  let whiteModel = existing.white_model || null;
  const uploaded = [];
  for (const file of files) {
    const kind = uploadKind(file);
    if (!kind) throw new Error(`${file.name}: ${t("upload.failed", { msg: "unsupported file" })}`);
    $("assetDropHint")?.classList.add("busy");
    const result = await uploadAssetFile(projectPath, file, kind);
    uploaded.push(result);
    if (kind === "ref" && !refs.includes(result.path)) refs.push(result.path);
    if (kind === "previz_manifest") previzManifest = result.path;
    if (kind === "previz") whiteModel = { proxy: result.path, version: "uploaded_previz" };
  }
  const body = { project: projectPath, show: showPath, shot_id: shotId };
  if (refs.length) body.ref_images = refs;
  if (previzManifest) body.previz_manifest = previzManifest;
  if (whiteModel) body.white_model = whiteModel;
  const currentTemplate = String(existing.template || "");
  if (refs.length || previzManifest || whiteModel) {
    body.mode = "ref2va";
    if (!currentTemplate || /t2va/i.test(currentTemplate)) body.template = "h3_c_ref2va768";
  }
  const data = await api("/api/shot/update", { method: "POST", body: JSON.stringify(body) });
  return { show: data.show, uploaded };
}

async function uploadToCurrentShot(files) {
  if (!state.project) {
    toast(t("upload.needProject"), "error");
    return;
  }
  if (!state.shot && state.show?.shots?.length) {
    await selectShot(state.show.shots[0].id);
  }
  if (!state.shot || !state.show) {
    toast(t("upload.needShot"), "error");
    return;
  }
  const list = Array.from(files || []).filter(Boolean);
  if (!list.length) return;
  try {
    toast(t("upload.uploading", { name: list.length === 1 ? list[0].name : `${list.length} files` }));
    const result = await attachUploads(
      state.project.path,
      state.show.path,
      state.shot.id,
      list,
      {
        ref_images: state.shot.ref_images || [],
        previz_manifest: state.show.previz_manifest || "",
        white_model: state.shot.white_model || null,
        template: state.shot.template || "",
      },
    );
    state.show = result.show;
    const updated = (state.show.shots || []).find((shot) => shot.id === state.shot.id);
    if (updated) state.shot = updated;
    renderSettings(state.shot);
    renderAssets(state.shot);
    renderBoard();
    toast(`${t("upload.attached")} · ${list.length}`, "ok");
  } catch (error) {
    toast(t("upload.failed", { msg: error.message }), "error");
  }
}

async function uploadNewProjectAssets(projectPath, showPath, files) {
  const list = Array.from(files || []).filter(Boolean);
  if (!list.length) return null;
  $("modalMsg").textContent = t("upload.uploading", { name: `${list.length} files` });
  return attachUploads(projectPath, showPath, "s01", list, {
    ref_images: [],
    previz_manifest: "",
    white_model: null,
    template: "h3_c_t2va768",
  });
}


function agentReasons(decision) {
  const refs = decision.ref_images || [];
  const reasons = [];
  if (decision.previz_manifest) {
    reasons.push(t("agent.reasonPreviz", { shot: decision.previz_shot || "previz" }));
  }
  if (refs.length) reasons.push(t("agent.reasonRefs", { n: refs.length }));
  if (!decision.previz_manifest && !refs.length) reasons.push(t("agent.reasonT2V"));
  reasons.push(t("agent.reasonFrames", { duration: decision.duration_s, frames: decision.length }));
  const quality = {
    fast: t("agent.qualityFast"),
    standard: t("agent.qualityStandard"),
    high: t("agent.qualityHigh"),
  }[decision.quality] || decision.quality;
  reasons.push(t("agent.reasonQuality", {
    quality,
    resolution: decision.resolution,
    profile: decision.profile ? ` + profile ${decision.profile}` : "",
  }));
  return reasons;
}

function selectAgentTab(name) {
  document.querySelectorAll("[data-agent-tab]").forEach((button) => {
    button.classList.toggle("active", button.dataset.agentTab === name);
  });
  document.querySelectorAll("[data-agent-panel]").forEach((panel) => {
    panel.hidden = panel.dataset.agentPanel !== name;
  });
}

async function openAgentApiModal() {
  const url = `${location.origin}/api/agent/schema`;
  $("agentApiUrl").textContent = url;
  $("agentApiSchema").textContent = t("assets.loading");
  $("agentMcpConfig").textContent = t("assets.loading");
  $("agentMcpCommand").textContent = "";
  $("agentConnectMeta").textContent = "";
  $("agentApiModal").hidden = false;
  selectAgentTab("zcode");
  try {
    const [schema, data] = await Promise.all([
      api("/api/agent/schema"),
      api("/api/agent/integration"),
    ]);
    $("agentApiSchema").textContent = JSON.stringify(schema.schema, null, 2);
    const integration = data.integration;
    state.agentIntegration = integration;
    $("agentMcpConfig").textContent = JSON.stringify(integration.config, null, 2);
    $("agentMcpCommand").textContent = integration.command;
    $("openAgentsMd").href = "/AGENTS.md";
    $("agentConnectMeta").textContent = [
      t("agentApi.toolCount", { n: integration.tools.length }),
      integration.config_written
        ? t("agentApi.configWritten", { path: integration.config_path })
        : t("agentApi.configMissing", { path: integration.config_path }),
    ].join(" · ");
  } catch (error) {
    $("agentMcpConfig").textContent = error.message;
    $("agentApiSchema").textContent = error.message;
  }
}

async function copyText(value, okKey) {
  try {
    await navigator.clipboard.writeText(value);
    toast(t(okKey), "ok");
  } catch {
    toast(value, "");
  }
}

async function copyAgentMcp() {
  const integration = state.agentIntegration;
  const value = integration ? JSON.stringify(integration.config, null, 2) : $("agentMcpConfig").textContent;
  await copyText(value, "agentApi.copiedMcp");
}

async function copyAgentPrompt() {
  const integration = state.agentIntegration;
  const value = integration ? integration.prompt : $("agentMcpConfig").textContent;
  await copyText(value, "agentApi.copiedPrompt");
}

async function copyAgentApiUrl() {
  await copyText($("agentApiUrl").textContent, "agentApi.copied");
}

const ASSISTANT_STORAGE = "h3-studio-assistant-chat";

function assistantStoredMessages() {
  try {
    const raw = JSON.parse(localStorage.getItem(ASSISTANT_STORAGE) || "[]");
    return Array.isArray(raw) ? raw.slice(-30) : [];
  } catch {
    return [];
  }
}

function saveAssistantMessages() {
  try {
    localStorage.setItem(ASSISTANT_STORAGE, JSON.stringify(state.assistantMessages.slice(-30)));
  } catch {
    /* ignore quota errors */
  }
}

function renderAssistantMessages() {
  const box = $("assistantMessages");
  if (!state.assistantMessages.length) {
    box.innerHTML = `<div class="assistant-empty">${esc(t("assistant.empty"))}</div>`;
    return;
  }
  box.innerHTML = state.assistantMessages.map((message) => {
    const role = message.role === "user" ? "user" : "assistant";
    const classes = ["assistant-msg", role, message.error ? "error" : ""].filter(Boolean).join(" ");
    const trace = message.trace?.length ? `
      <details class="assistant-tools">
        <summary>${esc(t("assistant.tools", { n: message.trace.length }))}</summary>
        <ul>${message.trace.map((item) => `
          <li><span class="${item.ok ? "assistant-tool-ok" : "assistant-tool-fail"}">${item.ok ? "✓" : "×"}</span>
          ${esc(item.name)}${item.summary ? ` · ${esc(item.summary)}` : ""}${item.error ? ` · ${esc(item.error)}` : ""}</li>`).join("")}
        </ul>
      </details>` : "";
    const projects = message.projects?.length ? `
      <div class="assistant-projects">${message.projects.map((project) => `
        <button class="assistant-project" data-open-project="${esc(project.path)}">
          <b>${esc(project.title || project.name)}</b>
          <span>${esc(project.status || "")} · ${esc(project.name || "")}</span>
        </button>`).join("")}</div>` : "";
    return `<div class="${classes}">
      <div class="assistant-bubble">${esc(message.content)}</div>
      ${trace}${projects}
    </div>`;
  }).join("");
  if (state.assistantBusy) {
    box.insertAdjacentHTML("beforeend", `<div class="assistant-msg assistant assistant-pending"><div class="assistant-bubble">${esc(t("assistant.thinking"))}</div></div>`);
  }
  box.scrollTop = box.scrollHeight;
}

function setAssistantView(settings) {
  state.assistantSettings = settings;
  $("assistantSetup").hidden = !settings;
  $("assistantChatView").hidden = settings;
  if (!settings) renderAssistantMessages();
}

function assistantConfigState() {
  const cfg = state.assistantConfig;
  if (!cfg) return;
  $("assistantModelPill").textContent = cfg.configured
    ? t("assistant.configured", { model: cfg.model })
    : t("assistant.notConfigured");
  $("assistantModelPill").className = "badge " + (cfg.configured ? "success" : "idle");
  $("assistantBaseUrl").value = cfg.base_url || "";
  $("assistantModel").value = cfg.model || "";
  $("assistantTemperature").value = cfg.temperature ?? 0.4;
  $("assistantMaxTokens").value = cfg.max_tokens ?? 4096;
  $("assistantApiKey").value = "";
  $("assistantApiKey").placeholder = cfg.api_key_set
    ? t("assistant.keySaved", { mask: cfg.api_key_masked })
    : t("assistant.keyMissing");
}

async function loadAssistantConfig() {
  try {
    const data = await api("/api/assistant/config");
    state.assistantConfig = data.config;
    assistantConfigState();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function openAssistant() {
  $("assistantPanel").hidden = false;
  if (!state.assistantMessages.length) state.assistantMessages = assistantStoredMessages();
  if (!state.assistantConfig) await loadAssistantConfig();
  const configured = Boolean(state.assistantConfig?.configured);
  setAssistantView(!configured);
  if (!configured) $("assistantConfigState").textContent = t("assistant.configFirst");
  renderAssistantMessages();
  setTimeout(() => $("assistantInput")?.focus(), 50);
}

function closeAssistant() {
  $("assistantPanel").hidden = true;
}

async function persistAssistantConfig() {
  const body = {
    base_url: $("assistantBaseUrl").value.trim(),
    model: $("assistantModel").value.trim(),
    temperature: Number($("assistantTemperature").value || 0.4),
    max_tokens: Number($("assistantMaxTokens").value || 4096),
  };
  const key = $("assistantApiKey").value.trim();
  if (key) body.api_key = key;
  const data = await api("/api/assistant/config", { method: "POST", body: JSON.stringify(body) });
  state.assistantConfig = data.config;
  assistantConfigState();
  return data.config;
}

async function saveAssistantConfig() {
  try {
    $("saveAssistantConfig").disabled = true;
    $("assistantConfigState").textContent = "";
    const cfg = await persistAssistantConfig();
    $("assistantConfigState").textContent = t("assistant.saved");
    toast(t("assistant.saved"), "ok");
    if (cfg.configured) setAssistantView(false);
  } catch (error) {
    $("assistantConfigState").textContent = error.message;
    toast(error.message, "error");
  } finally {
    $("saveAssistantConfig").disabled = false;
  }
}

async function testAssistantConfig() {
  try {
    $("testAssistantConfig").disabled = true;
    $("assistantConfigState").textContent = t("assistant.testing");
    const body = {
      base_url: $("assistantBaseUrl").value.trim(),
      model: $("assistantModel").value.trim(),
      temperature: Number($("assistantTemperature").value || 0.4),
      max_tokens: Number($("assistantMaxTokens").value || 4096),
    };
    const key = $("assistantApiKey").value.trim();
    if (key) body.api_key = key;
    const data = await api("/api/assistant/test", { method: "POST", body: JSON.stringify(body) });
    const message = `${t("assistant.testOk", { model: data.model, ms: data.latency_ms })} · ${t("assistant.testSaveHint")}`;
    $("assistantConfigState").textContent = message;
    toast(message, "ok");
  } catch (error) {
    $("assistantConfigState").textContent = error.message;
    toast(error.message, "error");
  } finally {
    $("testAssistantConfig").disabled = false;
  }
}

async function refreshAssistantProjectIndex() {
  try {
    const data = await api("/api/projects");
    state.projects = data.projects || [];
    renderProjects();
  } catch {
    /* the chat result already tells the user what changed */
  }
}

async function sendAssistantMessage() {
  const text = $("assistantInput").value.trim();
  if (!text) {
    toast(t("assistant.needMessage"), "error");
    return;
  }
  if (state.assistantBusy) return;
  if (!state.assistantConfig?.configured) {
    setAssistantView(true);
    toast(t("assistant.configFirst"), "error");
    return;
  }
  const history = state.assistantMessages
    .slice(-12)
    .filter((message) => !message.error && message.content)
    .map((message) => ({ role: message.role, content: message.content }));
  state.assistantMessages.push({ role: "user", content: text });
  saveAssistantMessages();
  $("assistantInput").value = "";
  state.assistantBusy = true;
  $("assistantSend").disabled = true;
  renderAssistantMessages();
  try {
    const data = await api("/api/assistant/chat", {
      method: "POST",
      body: JSON.stringify({
        message: text,
        history,
        project: state.project?.path || "",
        shot_id: state.shot?.id || "",
      }),
    });
    state.assistantMessages.push({
      role: "assistant",
      content: data.reply,
      trace: data.tool_trace || [],
      projects: data.projects || [],
    });
    saveAssistantMessages();
    if (data.projects?.length) await refreshAssistantProjectIndex();
  } catch (error) {
    state.assistantMessages.push({
      role: "assistant",
      content: t("assistant.error", { msg: error.message }),
      error: true,
    });
    saveAssistantMessages();
  } finally {
    state.assistantBusy = false;
    $("assistantSend").disabled = false;
    renderAssistantMessages();
  }
}

function newAssistantChat() {
  if (state.assistantBusy) return;
  state.assistantMessages = [];
  localStorage.removeItem(ASSISTANT_STORAGE);
  renderAssistantMessages();
  toast(t("assistant.cleared"), "ok");
}

function openAgentModal() {
  if (!state.project) {
    toast(t("toast.selectFirst"), "error");
    return;
  }
  const refs = state.project.refs || [];
  $("agentRefs").innerHTML = refs.length
    ? refs.map((path, index) => `
        <label class="ref-check">
          <input type="checkbox" value="${esc(path)}" checked>
          <img src="${mediaUrl(state.project.path.replace(/[\\/]+$/, "") + "/" + path)}" alt="">
          <span>${esc(path.replace(/^refs\//, ""))}</span>
        </label>`).join("")
    : `<div class="muted small agent-empty">${esc(t("agent.noRefs"))}</div>`;
  const previz = state.project.previz_manifests || [];
  $("agentPreviz").innerHTML = `<option value="">${esc(t("agent.none"))}</option>` + previz.map((path) =>
    `<option value="${esc(path)}">${esc(path)}</option>`
  ).join("");
  $("agentIdea").value = "";
  $("agentPrompt").value = "";
  $("agentDuration").value = "5";
  $("agentAspect").value = "16:9";
  $("agentQuality").value = "standard";
  $("agentMsg").textContent = t("agent.hint");
  $("agentModal").hidden = false;
  $("agentIdea").focus();
}

async function compileAgent() {
  if (!state.project) return;
  const idea = $("agentIdea").value.trim();
  const prompt = $("agentPrompt").value.trim();
  if (!idea && !prompt) {
    $("agentMsg").textContent = t("agent.needIdea");
    return;
  }
  const refs = Array.from($("agentRefs").querySelectorAll("input[type=checkbox]:checked"))
    .map((input) => input.value);
  $("compileAgent").disabled = true;
  $("agentMsg").textContent = t("agent.compiling");
  try {
    const data = await api("/api/agent/compile", {
      method: "POST",
      body: JSON.stringify({
        project: state.project.path,
        idea,
        prompt,
        ref_images: refs,
        previz_manifest: $("agentPreviz").value,
        duration_s: Number($("agentDuration").value),
        aspect: $("agentAspect").value,
        quality: $("agentQuality").value,
      }),
    });
    $("agentModal").hidden = true;
    await openProject(state.project.path, { show: "show_agent.json" });
    toast(t("agent.done", { reasons: agentReasons(data.decision).join(" · ") }), "ok");
    switchTab("prompt");
  } catch (error) {
    $("agentMsg").textContent = error.message;
  } finally {
    $("compileAgent").disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  applyTheme();
  applyLanguage();
  setJobBadge(null);
  renderSaveState();
  renderPromptCount();
  $("railToggle").addEventListener("click", toggleRail);
  $("langSwitch").addEventListener("click", (event) => {
    const button = event.target.closest("[data-lang]");
    if (button) setLanguage(button.dataset.lang);
  });
  $("themeBtn").addEventListener("click", toggleTheme);
  $("queueBtn").addEventListener("click", openQueue);
  $("closeQueue").addEventListener("click", closeQueue);
  $("queueScrim").addEventListener("click", closeQueue);
  $("queueDrawer").addEventListener("click", (event) => {
    const cancel = event.target.closest("[data-queue-cancel]");
    if (cancel) {
      cancelQueueJob(cancel.dataset.queueCancel);
      return;
    }
    const retry = event.target.closest("[data-queue-retry]");
    if (retry) {
      retryQueueJob(retry.dataset.queueRetry);
      return;
    }
    const open = event.target.closest("[data-queue-open]");
    if (open) {
      const job = state.jobs.find((item) => item.id === open.dataset.queueOpen);
      if (job) {
        closeQueue();
        openJob(job.id);
      }
    }
  });
  $("refreshBtn").addEventListener("click", () => loadProjects({
    project: state.project?.path,
    show: state.show ? $("showSelect").value : undefined,
  }));
  $("newProjectBtn").addEventListener("click", openNewProjectModal);
  $("editShotBtn").addEventListener("click", openShotSettingsModal);
  $("closeShotSettings").addEventListener("click", () => { $("shotSettingsModal").hidden = true; });
  $("saveShotSettings").addEventListener("click", saveShotSettings);
  $("shotSettingsModal").addEventListener("click", (event) => {
    if (event.target === $("shotSettingsModal")) $("shotSettingsModal").hidden = true;
  });
  $("shotSettings").addEventListener("change", (event) => {
    if (event.target.id === "settingMode") {
      const template = $("settingTemplate");
      if (!template) return;
      if (event.target.value === "t2v" && template.value === "h3_c_ref2va768") {
        template.value = "h3_c_t2va768";
      } else if (event.target.value === "ref2va" && template.value === "h3_c_t2va768") {
        template.value = "h3_c_ref2va768";
      }
      return;
    }
    if (event.target.id === "settingResolution") {
      const custom = $("settingResolutionCustom");
      if (!custom) return;
      if (event.target.value === "custom") {
        custom.classList.remove("hidden");
        custom.focus();
      } else {
        custom.classList.add("hidden");
        custom.value = "";
      }
    }
  });
  $("shotSettings").addEventListener("input", (event) => {
    if (event.target.id !== "settingStepsCustom") return;
    $("settingSteps")?.querySelectorAll(".step-chip").forEach((chip) => chip.classList.remove("active"));
  });
  $("shotSettings").addEventListener("click", (event) => {
    const stepButton = event.target.closest("[data-step-profile]");
    if (stepButton) {
      const hidden = $("settingProfile");
      if (hidden) hidden.value = stepButton.dataset.stepProfile || "";
      const custom = $("settingStepsCustom");
      if (custom) custom.value = "";
      $("settingSteps")?.querySelectorAll(".step-chip").forEach((chip) => {
        chip.classList.toggle("active", chip === stepButton);
      });
      return;
    }
    const button = event.target.closest("button");
    if (!button) return;
    if (button.id === "settingRandomSeed") randomizeSettingSeed();
    if (button.id === "settingEditRefs") openShotSettingsModal({ focus: "refs" });
    if (button.id === "applyShotSettings") applyTaskSettings();
  });
  $("agentApiBtn").addEventListener("click", openAgentApiModal);
  $("closeAgentApi").addEventListener("click", () => { $("agentApiModal").hidden = true; });
  $("copyAgentApi").addEventListener("click", copyAgentApiUrl);
  $("copyAgentMcp").addEventListener("click", copyAgentMcp);
  $("copyAgentPrompt").addEventListener("click", copyAgentPrompt);
  document.querySelectorAll("[data-agent-tab]").forEach((button) => {
    button.addEventListener("click", () => selectAgentTab(button.dataset.agentTab));
  });
  $("assistantBtn").addEventListener("click", openAssistant);
  $("closeAssistant").addEventListener("click", closeAssistant);
  $("assistantSettingsBtn").addEventListener("click", () => setAssistantView(!state.assistantSettings));
  $("assistantBackBtn").addEventListener("click", () => setAssistantView(false));
  $("assistantNewBtn").addEventListener("click", newAssistantChat);
  $("saveAssistantConfig").addEventListener("click", saveAssistantConfig);
  $("testAssistantConfig").addEventListener("click", testAssistantConfig);
  $("assistantMcpBtn").addEventListener("click", openAgentApiModal);
  $("assistantSend").addEventListener("click", sendAssistantMessage);
  $("assistantInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendAssistantMessage();
    }
  });
  $("assistantPreset").addEventListener("change", (event) => {
    const [base, model] = String(event.target.value || "").split("|");
    if (!base) return;
    $("assistantBaseUrl").value = base;
    $("assistantModel").value = model || "";
    if (base.includes("127.0.0.1:11434") && !$("assistantApiKey").value) {
      $("assistantApiKey").value = "ollama";
    }
  });
  $("assistantMessages").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-open-project]");
    if (!button) return;
    closeAssistant();
    try {
      await openProject(button.dataset.openProject);
    } catch (error) {
      toast(error.message, "error");
    }
  });
  $("agentApiModal").addEventListener("click", (event) => {
    if (event.target === $("agentApiModal")) $("agentApiModal").hidden = true;
  });
  $("editProjectBtn").addEventListener("click", openProjectMetaModal);
  $("closeProjectMeta").addEventListener("click", () => { $("projectMetaModal").hidden = true; });
  $("saveProjectMeta").addEventListener("click", saveProjectMeta);
  $("projectMetaModal").addEventListener("click", (event) => {
    if (event.target === $("projectMetaModal")) $("projectMetaModal").hidden = true;
  });
  $("agentBtn").addEventListener("click", openAgentModal);
  $("closeAgent").addEventListener("click", () => { $("agentModal").hidden = true; });
  $("compileAgent").addEventListener("click", compileAgent);
  $("agentModal").addEventListener("click", (event) => { if (event.target === $("agentModal")) $("agentModal").hidden = true; });
  $("cancelCreate").addEventListener("click", () => { $("modal").hidden = true; });
  $("createProject").addEventListener("click", createProject);
  $("modal").addEventListener("click", (event) => { if (event.target === $("modal")) $("modal").hidden = true; });
  $("showSelect").addEventListener("change", (event) => openShow(event.target.value).catch((error) => toast(error.message, "error")));
  $("viewSwitch").addEventListener("click", (event) => {
    const button = event.target.closest("[data-view]");
    if (button) setView(button.dataset.view);
  });
  $("progressShots").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-progress-shot]");
    if (!chip) return;
    const shotId = chip.dataset.progressShot;
    if (!state.show || !(state.show.shots || []).some((shot) => shot.id === shotId)) return;
    setView("shots", { focusInspector: true });
    selectShot(shotId).catch((error) => toast(error.message, "error"));
  });
  $("assetFilterChips").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-asset-filter]");
    if (!chip) return;
    state.assetFilter = chip.dataset.assetFilter;
    renderAssetFilterChips();
    renderAssetGallery();
  });
  $("projectAssetGrid").addEventListener("click", (event) => {
    const card = event.target.closest("[data-asset-id]");
    if (card) openAsset(card.dataset.assetId);
  });
  $("closeAsset").addEventListener("click", closeAsset);
  $("assetModal").addEventListener("click", (event) => {
    if (event.target === $("assetModal")) closeAsset();
  });
  $("assetOpenShot").addEventListener("click", (event) => {
    openShotFromAsset(event.currentTarget.dataset.shotId);
  });
  $("assetRelated").addEventListener("click", (event) => {
    const card = event.target.closest("[data-related-id]");
    if (card) renderAssetDetail(card.dataset.relatedId);
  });
  $("assetUsedBy").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-shot-id]");
    if (chip) openShotFromAsset(chip.dataset.shotId);
  });
  $("assetGrid").addEventListener("click", (event) => {
    const takeButton = event.target.closest("[data-asset-take]");
    if (takeButton) {
      const take = (state.shot?.takes || []).find((item) => item.id === takeButton.dataset.assetTake);
      if (take?.output) {
        renderPreview(state.shot, take);
        switchTab("job");
      }
      return;
    }
    if (event.target.closest("[data-preview-current]")) {
      renderPreview(state.shot, state.currentJob);
      switchTab("job");
    }
  });
  ["uploadRefs", "uploadPreviz", "uploadManifest"].forEach((id) => {
    const input = $(id);
    if (!input) return;
    input.addEventListener("change", async () => {
      const files = Array.from(input.files || []);
      input.value = "";
      await uploadToCurrentShot(files);
    });
  });
  const uploadBox = $("assetUpload");
  if (uploadBox) {
    uploadBox.addEventListener("dragover", (event) => {
      event.preventDefault();
      uploadBox.classList.add("dragging");
    });
    uploadBox.addEventListener("dragleave", () => uploadBox.classList.remove("dragging"));
    uploadBox.addEventListener("drop", async (event) => {
      event.preventDefault();
      uploadBox.classList.remove("dragging");
      await uploadToCurrentShot(event.dataTransfer?.files);
    });
  }
  $("globalSearch").addEventListener("input", (event) => {
    state.search = event.target.value;
    renderProjects();
    renderBoard();
  });
  $("projectList").addEventListener("click", (event) => {
    const card = event.target.closest("[data-project]");
    if (card) openProject(card.dataset.project).catch((error) => toast(error.message, "error"));
  });
  $("jobList").addEventListener("click", (event) => {
    const rename = event.target.closest("[data-job-rename]");
    if (rename) {
      event.stopPropagation();
      openRenameJob(rename.dataset.jobRename);
      return;
    }
    const row = event.target.closest("[data-job]");
    if (row) openJob(row.dataset.job);
  });
  $("renameCurrentJob").addEventListener("click", () => {
    if ($("renameCurrentJob").dataset.job) openRenameJob($("renameCurrentJob").dataset.job);
  });
  $("closeRenameJob").addEventListener("click", () => { $("renameJobModal").hidden = true; });
  $("saveJobName").addEventListener("click", saveJobName);
  $("renameJobInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      saveJobName();
    }
  });
  $("renameJobModal").addEventListener("click", (event) => {
    if (event.target === $("renameJobModal")) $("renameJobModal").hidden = true;
  });
  $("takeStrip").addEventListener("click", (event) => {
    const accept = event.target.closest("[data-take-accept]");
    if (accept) {
      toggleTakeAccept(accept.dataset.takeAccept, accept.dataset.takeOn === "1");
      return;
    }
    const rerun = event.target.closest("[data-take-rerun]");
    if (rerun) {
      rerunTake(rerun.dataset.takeRerun);
      return;
    }
    const remove = event.target.closest("[data-take-delete]");
    if (remove) {
      openDeleteTake(remove.dataset.takeDelete);
      return;
    }
    const preview = event.target.closest("[data-take-preview]");
    if (preview) {
      const take = (state.shot?.takes || []).find((item) => item.id === preview.dataset.takePreview);
      if (take?.output) {
        renderPreview(state.shot, take);
        switchTab("job");
      }
    }
  });
  $("takeStrip").addEventListener("change", (event) => {
    const checkbox = event.target.closest("[data-take-compare]");
    if (!checkbox) return;
    if (!toggleTakeCompare(checkbox.dataset.takeCompare, checkbox.checked)) {
      checkbox.checked = false;
      renderTakes(state.shot);
    }
  });
  $("compareTakesBtn").addEventListener("click", openTakeCompare);
  $("chainNextBtn").addEventListener("click", chainNextShot);
  $("closeTakeCompare").addEventListener("click", () => { $("takeCompareModal").hidden = true; });
  $("cancelDeleteTake").addEventListener("click", closeDeleteTake);
  $("confirmDeleteTake").addEventListener("click", confirmDeleteTake);
  $("deleteTakeModal").addEventListener("click", (event) => {
    if (event.target === $("deleteTakeModal")) closeDeleteTake();
  });
  $("takeCompareModal").addEventListener("click", (event) => {
    if (event.target === $("takeCompareModal")) $("takeCompareModal").hidden = true;
  });
  $("takeCompareGrid").addEventListener("click", (event) => {
    const accept = event.target.closest("[data-take-accept]");
    if (accept) {
      toggleTakeAccept(accept.dataset.takeAccept, accept.dataset.takeOn === "1");
      return;
    }
    const rerun = event.target.closest("[data-take-rerun]");
    if (rerun) {
      rerunTake(rerun.dataset.takeRerun);
      return;
    }
    const remove = event.target.closest("[data-take-delete]");
    if (remove) {
      openDeleteTake(remove.dataset.takeDelete);
    }
  });
  $("shotGrid").addEventListener("click", (event) => {
    const play = event.target.closest("[data-shot-play]");
    const thumb = event.target.closest(".shot-thumb");
    const card = event.target.closest("[data-shot]");
    if (play || thumb) {
      const shotId = play ? play.dataset.shotPlay : card?.dataset.shot;
      const shot = (state.show?.shots || []).find((item) => item.id === shotId);
      if (shotId && shot?.output) {
        event.preventDefault();
        event.stopPropagation();
        selectShot(shotId, { play: true }).catch((error) => toast(error.message, "error"));
        return;
      }
    }
    if (card) selectShot(card.dataset.shot).catch((error) => toast(error.message, "error"));
  });
  $("filterChips").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-filter]");
    if (!chip) return;
    state.filter = chip.dataset.filter;
    renderChips();
    renderBoard();
  });
  $("tabs").addEventListener("click", (event) => {
    const tab = event.target.closest("[data-tab]");
    if (tab) switchTab(tab.dataset.tab);
  });
  $("saveBtn").addEventListener("click", () => savePrompt().then(() => toast(t("toast.promptSaved"), "ok")).catch((error) => toast(error.message, "error")));
  $("runBtn").addEventListener("click", run);
  $("rerunBtn").addEventListener("click", rerun);
  $("cancelJobBtn").addEventListener("click", cancelJob);
  $("retryFastBtn").addEventListener("click", retryFast);
  $("closeInspector").addEventListener("click", () => {
    $("inspector").classList.remove("open");
    if (window.innerWidth <= 1080) showInspectorEmpty();
  });
  $("promptText").addEventListener("input", () => {
    setSaveState("prompt.dirty");
    renderPromptCount();
  });
  $("fieldChips").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-index]");
    if (!chip) return;
    const index = Number(chip.dataset.index);
    $("promptText").focus();
    $("promptText").setSelectionRange(index, index);
    $("promptText").scrollTop = Math.max(0, index / 2);
  });
  document.addEventListener("error", (event) => {
    const target = event.target;
    if (target && target.tagName === "VIDEO") {
      toast(t("toast.videoFailed"), "error");
    }
  }, true);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.queueOpen) {
      closeQueue();
      return;
    }
    if (event.key === "Escape" && !$("renameJobModal").hidden) {
      $("renameJobModal").hidden = true;
      return;
    }
    if (event.key === "Escape" && !$("deleteTakeModal").hidden) {
      closeDeleteTake();
      return;
    }
    if (event.key === "Escape" && !$("assetModal").hidden) {
      closeAsset();
      return;
    }
    if (event.key === "Escape" && !$("assistantPanel").hidden && $("agentApiModal").hidden) {
      closeAssistant();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      savePrompt().then(() => toast(t("toast.promptSaved"), "ok")).catch((error) => toast(error.message, "error"));
    }
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      run();
    }
  });
  loadProjects();
  loadJobs();
  setInterval(loadJobs, 5000);
});
