# 验收项 D：格式、引用与功能校验报告

> **记录日期**：2026-12-19  
> **目标 Skill 目录**：`video-prompt-director/`

---

## 一、真实运行的确定性检查（已通过）

| 检查项目 | 执行命令 | 实际结果 |
| :--- | :--- | :--- |
| **Codex 官方规范校验** | `python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py ~/.codex/skills/video-prompt-director` | `PASS`（`Skill is valid!`） |
| **Skill 结构与内部链接校验** | `python3 ~/.codex/skills/video-prompt-director/scripts/check_prompt.py --check-skill ~/.codex/skills/video-prompt-director` | `PASS`（12 处相对引用全部存在，无死链，`agents/openai.yaml` 含 `$video-prompt-director`） |
| **B 项 41 秒鲁班墨子净稿校验** | `python3 .../check_prompt.py .../tests/luban_mozi_41s_clean_prompt.txt --duration 41 --max-chars 20000 --clean` | `PASS`（2604 字 / 上限 20000 字；15 段连续覆盖 `0.0s - 41.0s`，无空档/重叠/超时；0 项净稿污染） |
| **C1 科幻对战 20 秒竖屏净稿校验** | `python3 .../check_prompt.py .../tests/sample_c1_scifi_duel_20s_9x16.txt --duration 20 --clean` | `PASS`（855 字；4 段连续覆盖 `0.0s - 20.0s`；0 项净稿污染） |
| **C2 无打斗 15 秒竖屏净稿校验** | `python3 .../check_prompt.py .../tests/sample_c2_noncombat_morning_15s_9x16.txt --duration 15 --clean` | `PASS`（585 字；4 段连续覆盖 `0.0s - 15.0s`；0 项净稿污染） |
| **校验脚本反向异常用例测试** | 临时构造含空档（1.0s）、重叠（0.5s）、超时（12s vs 10s）、自评打分与越界声明（`已绑定原曲`、`保证爆款`）文本运行 `check_prompt.py` | `PASS`（全部返回 `exit=1` 并精准定位报错行与命中短语） |

---

## 二、人工审读与模拟示例检查（文本级核对）

- **A 项审查与三段改写**（[review_and_rewrites_luban_mozi.md](review_and_rewrites_luban_mozi.md)）：已按六段复盘结构覆盖 8 类问题，明确区分可见现象（用户复盘记录）、原稿可证设计与 `[待实验验证]` 推测；给出木鸢高位敞开翼面、8.5s 巨兽高潮分离对撞、2.0s 旋盾+侧推大动作破招三段改写，并交代了时间调拨来源与前后接点。
- **C3 / C4 模式隔离模拟示例**（[cross_genre_and_mode_tests.md](cross_genre_and_mode_tests.md)）：已验证「只审稿不改写」不输出完整重写稿、「只输出净稿」不含任何元信息与废话，且新题材不继承 41 秒/手绘/木臂/巨兽/《齐天大圣》等案例参数。

---

## 三、尚未验证项与明确限制（诚实披露）

1. **未审看原片与未读取原稿原文**：本次请求未附《鲁班VS墨子_可灵4.5_41秒手绘美术精修终稿.txt》与视频附件，A 项审查完全基于用户文字复盘记录，**不声称看过原片**。
2. **未调用真实视频模型生成**：按要求未调用付费生成接口；因此 B 项 41 秒净稿与 C1/C2 样本仅通过**文本结构、时间轴连续性与导演逻辑审核**，**不代表已经验证实际成片画面效果、打击感或可灵 4.5 真实出片表现**。
3. **未在独立 Codex CLI 会话中做真实隐式触发测试**：当前在 Antigravity 环境中完成了文件落盘、官方 `quick_validate.py` 校验和脚本测试，尚未新开独立 Codex 会话测试自然语言自动路由触发率；建议在 Codex 中直接用 `$video-prompt-director` 显式调用或结合真实提示词做首轮实测。
4. **精确用曲能力限制**：文字提示词中仅表达配乐风格与节奏意向，若需精确绑定原曲音频，仍须以目标平台实际的音频上传/参考音轨功能为准。
