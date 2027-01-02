# video-prompt-director

面向短视频创作者的中文视频提示词导演与审片 Skill（同时兼容 **Codex** 与 **Antigravity**）。

将创意转化为可直接提交给视频模型（可灵、即梦、海螺、Veo、Sora 等）的高水准单段中文提示词，也支持对旧稿进行导演级审稿、对照成片定位问题并进行定向修订。

## 按素材、影像形式与用途选择写法

设计密集场面时，[人物动作和反制](references/visual-story.md)说明专属手势怎样改变局势，[镜头穿行与特效层次](references/art-and-camera.md)处理地形、景深和遮挡，[动态光影和关键事件用时](references/scene-direction.md)核对光源、视线和时长。固定机位、局部换色和纪实项目按可改范围选用。

[分题材创作与审稿标准](references/creator-profile.md)列出 17 类主要观看目的，并用同一只瓷杯对照真人情感、科幻悬疑、武侠和广告的处理。混合题材根据观众最需要看懂的内容确定主次，允许不同段落切换重点。

- [动漫导演](references/animation-direction.md)从关键姿态与人物习惯编排动作，对比主效果的两种画法，逐对象复核作用与交接，再从实际机位预演。
- [特效导演](references/effects-direction.md)按用途处理发端、形态、运动、照明与余波，分开设计碰撞、反制和范围。跨集可用[系列对照表](references/series-effects.md)比对固定特征与本次安排。净稿风险检查提示重复强闪、媒介和明暗冲突。
- [分题材导演处理](references/genre-direction.md)在同一条片中切换观看目的，处理悬疑广告、固定机位表演、手工教学、纪实素材、舞蹈循环等。
- [体育动作与竞技镜头](references/sports-direction.md)按实际项目处理身体支撑、传接与空位、竞速参照、动态质感和体育摄影。复杂镜头可结合[生成方式第 7 节](references/input-modes.md)检查画幅、观看顺序和模型控制范围。
- [原创美术与动态表现](references/style-direction.md)用同一场戏比较画法，检查角色轮廓、空间、色彩与动作能否在小屏保留作品个性。独立作品查雷同，系列保留共性。
- [画面张力与动作爆发](references/visual-tension.md)分别判断画面强度与观众牵挂。静戏看选择，强动作分开查主体、特效和摄影机。[动作节奏范例](references/action-rhythms.md)提供 11 种完整调度。根据场景借用节奏，保留原有精美质感和华丽身段。
- [改稿复核](references/revision.md)在动笔前记录原稿长处，逐事件对照各版本，复核动作表现、美术与时长取舍，交付前找出原稿更好的地方，成片到手后按实际表现再修。带时码的两版可用 `python3 scripts/compare_revisions.py 原稿.txt 新稿.txt 对照.json` 辅助核算。对照表写法见该页末尾，短语命中不能证明画面效果。
- [美术细节与运镜](references/art-and-camera.md)按景别呈现线条、材质与光色。强动作戏用镜头追越、穿行与节拍错开保留华丽招式。跨段回收区分原物与同类呼应。
- [从题材出发设计画面与结尾](references/visual-story.md)从原型和媒介找动作，安排反制或回应，用环境、机位和构图体现变化，再按题材选择高潮和结尾。克制的生活流、纪实片、局部转绘都可只用一项。
- [动作与奇观设计](references/spectacle.md)从小处示范能力，沿用同一规律放大场面，用不同的攻防结果表现性格。变身保留身份，材料转移交代归属。复盘时分开评估原稿、执行与观感。
- [场面设计与声画节奏](references/scene-direction.md)用不同题材的短例说明如何引导视线、设计标志性画面、区分人物动作、安排节奏与光色、衔接声音和镜头，并在信息过多时取舍。
- [动作与连续性检查](references/director-method.md)第四节覆盖动作逆推、肢体占用、关键帧构图、伏笔回收及道具状态。润色前后核对物理细节，攻击或交接时检查距离、障碍和时机。高潮段落按观看顺序分配信息，特效最强时也要保住指定主体的辨识度。
- [跨镜动作与空间](references/continuity.md)检查画外运动与支撑、观众如何理解动作规律、移动中的地标、相似道具与遮挡过程。
- [多版本审片与局部修复](references/review-template.md)按事件对齐不同版本，标明证据不足的区间，选出保留版本并限定修改范围。
- [生成与编辑方式](references/input-modes.md)覆盖文生、首帧、首尾帧、多参考、续写、局部编辑、整片转绘、音频驱动与循环。第六节以同一滴失重咖啡演示六种写法，第八节讲可灵 4.5 动作段试写和更换模型入口，第九节区分创作助手、模型直出、独立分镜与后期分轨。
- [影像形式与题材](references/visual-language.md)涵盖真人、二维、三维、定格、真人特效合成。科幻、悬疑、动作、纪录、产品、口播等需求可以组合。真人科幻用演员动作和光影证实异常现象，三维产品广告通过材质与运动展示可见特征。
- 默认给一份中文净稿，沿用创作者已经确定的设定。只审稿不改写、只改某段、成片复盘分别处理。审片时区分可见事实和需要生成验证的推测。
- 个人偏好与项目条件分开。复杂镜头保留创作目标，优先重排构图、时机与信息。无需把过往案例的时长、画面风格或打斗情节带进新任务。

试制前用[复盘模板第三节](references/review-template.md)确定原速能看懂的变化与定格应保住的质感。按实际生成次数和素材秒数估算用量。

## 目录结构

```text
video-prompt-director/
├── SKILL.md                                   # 核心入口：触发条件、模式路由、七步工作流与输出契约
├── agents/openai.yaml                         # Codex UI 元数据与调用策略
├── references/
│   ├── input-modes.md                         # 输入方式、参考素材和台词调度
│   ├── animation-direction.md                 # 原画、角色战法、招式选案和视点预演
│   ├── genre-direction.md                     # 观看目标、混合题材与画幅取舍
│   ├── story-check.md                         # 同镜、持续时长与首次揭晓的核对方法
│   ├── visual-story.md                        # 原型与风格、环境与机位、高潮和主题回收
│   ├── style-direction.md                     # 风格提取、动态表现和媒介迁移
│   ├── visual-language.md                     # 真人、科幻等影像形式与题材写法
│   ├── scene-direction.md                     # 视觉焦点、人物动作、光色与声画节奏
│   ├── art-and-camera.md                      # 画面细节、镜头路线、密集动作和道具回收
│   ├── sports-direction.md                    # 体育动作、球路、竞速、动态材质与原速复查
│   ├── fight-direction.md                     # 攻防、招式机制、动作张力与原速验收
│   ├── weapon-and-acting-craft.md             # 冷兵器力学、残影边界、文武微表演与防穿帮规范
│   ├── take-check.md                          # 人工标记格式与核算示例
│   ├── action-rhythms.md                      # 近战、追逐、竞赛等整段节奏示例
│   ├── visual-tension.md                      # 画面张力、动作爆发与专项复查
│   ├── spectacle.md                           # 视觉风格、能力运用、攻防结果、材料转化
│   ├── continuity.md                          # 跨镜动作、动态空间、道具辨识与遮挡
│   ├── director-method.md                     # 跨题材可复用的导演方法论
│   ├── creator-profile.md                     # 创作者默认偏好（可按个人审美自由定制）
│   ├── revision.md                            # 逐事件改稿复核与成片验收
│   ├── review-template.md                     # 对照片稿复盘六段结构与模式隔离红线
│   └── regression-case-luban-mozi.md          # 《鲁班 VS 墨子》回归案例（8 条反例 + 4 条正例本质）
├── scripts/
│   ├── view_checks.py                         # 分镜内的文字依据与可见性风险
│   ├── motion_checks.py                       # 局部时段、节奏与机位复核
│   ├── effect_checks.py                       # 强闪、媒介与明暗提示
│   ├── check_series.py                        # 只读比对项目提供的系列记录
│   ├── check_cuts.py                          # 显式跨镜状态机校验（道具归属/伤损/一次性事件）
│   ├── check_take.py                          # 核算成片的事件顺序、时长与声画偏移
│   ├── compare_revisions.py                   # 对齐两稿事件，检查时长变化与关键短语位置
│   └── check_prompt.py                        # 确定性校验工具（时间轴 / 字数 / 净稿污染 / 引用检查）
├── tests/                                     # 回归审查、多题材净稿样本与验收报告
├── LICENSE                                    # MIT License
└── README.md
```

## 安装与更新

### 安装到 Codex

在 macOS 或 Linux 终端运行以下命令。若目标目录已存在，请先确认它是否已经是本仓库的本地副本。

```bash
mkdir -p ~/.codex/skills
git clone https://github.com/charlotte-12s/video-prompt-director.git ~/.codex/skills/video-prompt-director
```

打开新对话，输入 `$video-prompt-director` 和你的创作需求。下方有可直接试用的例子。

### 让 Antigravity 共用同一份 Skill（可选）

如果 `~/.agents/skills/video-prompt-director` 尚不存在，可以创建软链接。

```bash
mkdir -p ~/.agents/skills
ln -s ~/.codex/skills/video-prompt-director ~/.agents/skills/video-prompt-director
```

### 获取更新

```bash
git -C ~/.codex/skills/video-prompt-director pull --ff-only
```

软链接会让两端读取同一份本地文件。使用 Git 拉取更新前，请先保存个人修改，尤其是 [创作者偏好](references/creator-profile.md)。安装本 Skill 不会自动上传你的修改或对话。

## 调用示例

在 Codex（`$video-prompt-director`）或 Antigravity 中直接对话触发：

- **真人科幻图生视频**
  > 首帧里工程师已经伸手去接漂浮的水滴。6 秒真人科幻，保持这个机位，用水滴的运动让她察觉重力恢复。只给净稿。
- **产品局部编辑**
  > 原片 12 秒，仅在 3–5 秒、8–9 秒把手表玻璃上的白色高光改为暖金色。表盘、指针、手势和原声保持原样。写可提交的编辑提示词。
- **从零创作（只要净稿）**
  > 请使用 `$video-prompt-director`，帮我写一条 25 秒、9:16 竖屏、水墨国风的短视频提示词：李白月下舞剑斗青莲幻影。只要净稿，不要解释。
- **只审稿不改写**
  > 请使用 `$video-prompt-director`，只审稿不改写，帮我找出下面这段提示词的机位遮挡、时间过载和连续性冲突：[粘贴旧稿]
- **对照成片定向修订**
  > 请使用 `$video-prompt-director`，对照旧稿和生成视频复盘，保留已成功段落，只修订遮挡和高潮失衡问题，并给出最小对照测试方案。
- **多版本选片**
  > 三版素材长短不同，按开门、看到来人、松开把手这几个动作对齐。选最能看出她认出了对方的一版，用各版自己的时间点说明。只改选中版第一次出错的那一拍，保留台词和结尾。

## 设计打戏与复核成片

按[攻防设计与还原验收](references/fight-direction.md)检查视线、支点、速度变化、受击后的分离和特效归属。先用原速看懂谁做了什么，再用逐帧和原声确认。提示词通过文字检查，仍需单独验收成片。

已有人工标记时，参照[成片标记核算](references/take-check.md)使用 `scripts/check_take.py`。附带虚构样例。真实项目的标注、复盘和素材请放在技能仓库外，防止随技能同步。

## 确定性校验脚本用法

```bash
# 校验单份提示词净稿（时间轴覆盖/空档/重叠/终点、字符数上限、净稿污染检查）
python3 scripts/check_prompt.py tests/luban_mozi_41s_clean_prompt.txt --duration 41 --max-chars 20000 --clean

# 两张图、一段视频、零音频，要求显式时间轴与逐字台词
python3 scripts/check_prompt.py tests/sample_multiref_8s.txt --duration 8 --require-timeline --assets 2 1 0 --verbatim "船还没走。" --clean

# 局部改片允许保留未修改时段，duration 此时为源片总长
python3 scripts/check_prompt.py tests/sample_watch_edit.txt --duration 12 --source-ranges --clean

# 多行分镜可查看段落分布，定位需要回读的原文行
python3 scripts/check_prompt.py tests/luban_mozi_41s_clean_prompt.txt --segment-stats --duration 41

# 假设入口单次支持 3 至 8 秒。按剪辑区间逐条生成时核查素材用量
python3 scripts/check_prompt.py tests/sample_multiref_8s.txt --clip-range 3 8 --duration 8

# 对需要变速的稿件做额外文字复查
python3 scripts/check_prompt.py tests/sample_c1_scifi_duel_20s_9x16.txt --motion --clean

# 按实际文件计 UTF-8 字节，换行和空格也计入
python3 scripts/check_prompt.py tests/sample_multiref_8s.txt --clean --max-bytes 32768

# 校验 Skill 目录结构与内部相对链接完整性
python3 scripts/check_prompt.py --check-skill .

# 校验跨镜显式状态机（道具归属、伤损不可逆、一次性事件与总时长）
python3 scripts/check_cuts.py 状态表.json
```

`--assets` 按图片、视频、音频各自从 1 开始连续编号，检查形如 `@图片1`、`@video1` 的引用。仅在目标入口这样编号时使用，不验证平台是否已接收素材。`--verbatim` 检查每个指定片段是否原样出现，角色归属和语速仍需人工核对。

用 `--story-check` 核对[同镜交接、首次揭晓与展示时间](references/story-check.md)无需开动作模式。按需选用 same_view、interaction、first_show、visible_for。只核对文字与明示时段，实际同框、清晰度和持续时间需要回看。

`--motion` 提示跟拍锁景别、短拍视线冲突和效果掩盖受力等风险。REVIEW 默认返回 0，加 `--fail-on-review` 后返回 3，便于在批量检查时单独复核。指定连打时长可用[连续时段校验](references/story-check.md)里的 continuous 核对各轮衔接，用 speech 对照喊声。回片可用[人工标记](references/take-check.md)核算每轮覆盖、起音落点、画内位移和受力反应的间隔。脚本不自动判断打击感。

`--source-ranges` 用于同一源片中按序、互不重叠的编辑区间，可写成 3–5秒 或 00:03–00:05。不同源片分开检查。只解析能识别的区间，请另核对是否漏写目标时段。不要与完整时间轴校验混用。

画面时间轴支持 `【镜头01｜00:00—00:01.2｜起势】` 和 `【分镜2|1.2–3秒|落地】`。独立的【音乐与声音统一设计】【配乐时间轴】【音乐时间轴】【声音时间轴】【BGM时间轴】【配音时间轴】【旁白时间轴】【字幕时间轴】【拟音时间轴】【配音与逐句台本 · 后配】【原创配乐 · 后配】【拟音与落字 · 后配】章节允许数字序号，跳过其中的时码，直到明确的画面、分镜或镜头标题。段内【音效】仍计入。其他标题请核对解析结果，必要时单独校验画面部分。

`--clip-range MIN MAX` 接收当前入口的单次时长范围，要求完整画面时间轴。仅在逐段单独生成的假设下提示越界行，不会令片内快切校验失败。JSON 中的 `timeline.clip_range` 给出过短和过长行号。没有超长段时列出每段各生成一次的素材秒数下界，不含档位取整与重试。一次直出应将全片时长与实际档位对照，别把各段下界相加。

`--segment-stats` 要求完整时间轴，每段的时码单独起一行。统计从时码后到下段之前的非空文字行和非空白字符，含段名、对白和音效。遇到以“全片、全局、最终生成、最终质量、负面、附录、片尾说明”起头的独立【章节】或 Markdown 标题时停止计入当前段。其余未标记尾注会计入末段。可配合 `--json` 读取各段 `stats`。不与 `--source-ranges`、`--check-skill` 混用。统计仅帮助回读原文，字数和行数不能决定可拍性。

## License

本项目基于 [MIT License](LICENSE) 开源。
