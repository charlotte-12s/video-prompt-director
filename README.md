# video-prompt-director

面向短视频创作者的中文视频提示词导演与审片 Skill（同时兼容 **Codex** 与 **Antigravity**）。

将创意转化为可直接提交给视频模型（可灵、即梦、海螺、Veo、Sora 等）的高水准单段中文提示词，也支持对旧稿进行导演级审稿、对照成片定位问题并进行定向修订。

## 核心特点

- 按[实际输入](references/input-modes.md)区分文生、首帧、首尾帧、多参考、续写与局部编辑。按人物分配台词和反应时间，区分一次提交与一镜到底。

- **三层严格分离**：将「可复用导演原则」「创作者个人偏好」与「单次项目参数」拆分保存，不把特定画幅、时长、画风、武打题材或固定曲目焊死到通用流程中。
- **七步导演工作流**：任务判断 → 视觉卖点与高潮先行 → 内部时空预算与防过载 → 抽象词转可见画面 → 逐镜连续性核对 → 手机小屏静音盲看与失败推演 → 确定性校验与干净输出。
- **反降级、保野心**：面对复杂镜头优先调整构图、动作顺序、节奏与信息分配，不擅自降级成站桩、摆拍、慢动作水时长或推给后期补救。
- **模式严格隔离**：支持「从零创作」「只审稿不改写」「对照片稿复盘」「定向修订」「只输出净稿」，严禁越权输出或混入自评打分与空洞承诺。
- **确定性校验脚本**：自带 `scripts/check_prompt.py`，做字符数/上限统计、时间轴覆盖/空档/重叠/终点校验、净稿污染与越界声明检查以及 Skill 内部引用检查（明确不假装评判画面美感或成片效果）。

## 目录结构

```text
video-prompt-director/
├── SKILL.md                                   # 核心入口：触发条件、模式路由、七步工作流与输出契约
├── agents/openai.yaml                         # Codex UI 元数据与调用策略
├── references/
│   ├── input-modes.md                         # 输入方式、参考素材和台词调度
│   ├── director-method.md                     # 跨题材可复用的导演方法论
│   ├── creator-profile.md                     # 创作者默认偏好（可按个人审美自由定制）
│   ├── review-template.md                     # 对照片稿复盘六段结构与模式隔离红线
│   └── regression-case-luban-mozi.md          # 《鲁班 VS 墨子》回归案例（8 条反例 + 4 条正例本质）
├── scripts/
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

打开新对话，输入 `$video-prompt-director` 和你的创作需求。下方有三个可直接试用的例子。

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

- **从零创作（只要净稿）**
  > 请使用 `$video-prompt-director`，帮我写一条 25 秒、9:16 竖屏、水墨国风的短视频提示词：李白月下舞剑斗青莲幻影。只要净稿，不要解释。
- **只审稿不改写**
  > 请使用 `$video-prompt-director`，只审稿不改写，帮我找出下面这段提示词的机位遮挡、时间过载和连续性冲突：[粘贴旧稿]
- **对照成片定向修订**
  > 请使用 `$video-prompt-director`，对照旧稿和生成视频复盘，保留已成功段落，只修订遮挡和高潮失衡问题，并给出最小对照测试方案。

## 确定性校验脚本用法

```bash
# 校验单份提示词净稿（时间轴覆盖/空档/重叠/终点、字符数上限、净稿污染检查）
python3 scripts/check_prompt.py tests/luban_mozi_41s_clean_prompt.txt --duration 41 --max-chars 20000 --clean

# 两张图、一段视频、零音频，要求显式时间轴与逐字台词
python3 scripts/check_prompt.py tests/sample_multiref_8s.txt --duration 8 --require-timeline --assets 2 1 0 --verbatim "船还没走。" --clean

# 校验 Skill 目录结构与内部相对链接完整性
python3 scripts/check_prompt.py --check-skill .
```

`--assets` 按图片、视频、音频各自从 1 开始连续编号，检查形如 `@图片1`、`@video1` 的引用。仅在目标入口这样编号时使用，不验证平台是否已接收素材。`--verbatim` 检查每个指定片段是否原样出现，角色归属和语速仍需人工核对。

## License

本项目基于 [MIT License](LICENSE) 开源。
