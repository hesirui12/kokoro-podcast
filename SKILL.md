---
name: kokoro-podcast
description: 规范化的 Kokoro TTS 播客生成 skill。用官方 python `kokoro` 包（KPipeline, lang_code='z'）把多说话人中文脚本（markdown + [说话人] 标签）合成为播客音频，支持 8 个原生中文声音、中英混排、可配置停顿、QC 报告，输出 WAV/MP3。Use when the user wants to generate a podcast, audio show, 播客, 电台节目, dialogue TTS, or Chinese/English voiceover with Kokoro (本地开源 TTS)，or to write/edit/render a multi-speaker script with python kokoroTTS。
---

# kokoro-podcast

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.9_%7C_3.10_%7C_3.11_%7C_3.12-blue.svg)]()
[![kokoro](https://img.shields.io/badge/kokoro-%E2%89%A5_0.9.4-8A2BE2.svg)](https://pypi.org/project/kokoro/)
[![中文](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E5%8E%9F%E7%94%9F%E6%94%AF%E6%8C%81-brightgreen.svg)]()

用**官方 python `kokoro` 包**把**多说话人中文脚本**合成为**播客音频**的标准化流水线。一个入口命令、一种脚本格式、可复现的输出。

```
输入: 脚本 .md（[说话人] 台词 + frontmatter 配置）
 → podcast.py 分块 → kokoro KPipeline(lang_code='z') 逐说话人合成
 → 按 silence_ms 拼接 → 输出 .wav (+ 可选 .mp3) + 渲染报告
```

## 何时使用

- 用户要「做一个播客 / 电台节目 / 对话音频」，特别是**中文**。
- 用户要用 **kokoro / kokoroTTS**（本地开源 TTS）生成语音。
- 需要把已有文稿/对白脚本转成多人朗读的音频。
- 需要修改、重渲染、排查现有的 kokoro 播客项目。

不是本 skill 的职责（交给别处）：音乐/音效/混音母带（`/media-use`）、视频合成（`/hyperframes`）。

## 环境与安装（一次性）

```bash
cd <项目目录>
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -U kokoro "misaki[zh]" soundfile PyYAML
```

**Windows 中英混排（v1.1-zh）才需装 espeak-ng**：<https://github.com/espeak-ng/espeak-ng/releases> 的 `*.msi`。纯中文用标准模型无需 espeak-ng。首次合成自动下载模型 `hexgrad/Kokoro-82M`（~330MB）；国内网络慢时设 `export HF_ENDPOINT=https://hf-mirror.com`。

详细排查见 `references/troubleshooting.md`。

## 脚本格式（唯一规范）

`examples/demo_night_radio.md` 是完整示例。规范如下：

```markdown
---
title: 深夜电台                # 元信息（可选）
default_voice: zf_xiaoxiao     # 未显式分配的说话人用此声音（可选）
voices:                        # 说话人 → kokoro 声音 ID（推荐显式写全）
  主持人: zf_xiaoxiao
  嘉宾: zm_yunjian
speed: 1.0                     # 语速倍率（可选，默认 1.0）
silence_ms: 600                # 句间停顿毫秒（可选，默认 600）
---
[主持人] 大家好，欢迎收听本期节目。
[嘉宾] 谢谢邀请。
[旁白] 就这样，本期节目结束了。
```

规则：
1. 台词行 = `[说话人名] 台词`，说话人用中文方括号包裹。
2. `#` 开头或空行被忽略；`---` 包裹的 YAML 为配置。
3. 台词自动按中文标点分块（≤180 字/块），规避中文模型长句抢拍。
4. **所有说话人都必须分配声音**（frontmatter `voices` 或 `default_voice`），否则报错并列出可用声音——严格即规范。

## 使用（标准化工作流）

```bash
# 1) 预览：解析 + QC 报告，不合成
python scripts/podcast.py examples/demo_night_radio.md --dry-run

# 2) 合成
python scripts/podcast.py examples/demo_night_radio.md -o out/demo.wav

# 3) 常用参数
python scripts/podcast.py 脚本.md -o out/podcast.wav \
  --speed 0.95 --silence-ms 800 --mp3

# 4) 查看中文声音表
python scripts/podcast.py --list-voices
```

### 建议的 agent 流程

1. **确认需求**：单口/双人/多人、时长、主题、语气 → 决定说话人数量与声音（见 `references/voices.md` 选角建议）。
2. **写脚本**：按上面规范产出 `.md`。写完整句子（短句音质弱）；可用「旁白」做开场/结尾。
3. **环境检查**：`python scripts/podcast.py --list-voices` 能跑通即可；缺失依赖按安装步骤处理。
4. **先 dry-run**：核对说话人、字数、分块数，确认无「未分配声音」错误。
5. **合成**：渲染并确认输出时长与预期（1 分钟音频 ≈ 每分钟 ~1200–1600 字台词）。
6. **质检交付**：听一遍（或抽查片段），确认无误音/抢拍/漏句；输出文件路径交付给用户。

### 选角速查

| 角色 | 推荐声音 |
| --- | --- |
| 主持人/旁白（女） | `zf_xiaoxiao` |
| 主持人（男） | `zm_yunxi` |
| 嘉宾（男，与女主持对话） | `zm_yunjian` |
| 嘉宾（女，与男主持对话） | `zf_xiaoyi` |

完整 8 声音表（zf_xiaobei/zf_xiaoni/zf_xiaoxiao/zf_xiaoyi/zm_yunjian/zm_yunxi/zm_yunxia/zm_yunyang）与质量说明见 `references/voices.md`。

## CLI 参考（podcast.py）

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `script` | — | 脚本路径（必填） |
| `-o/--output` | `podcast.wav` | 输出音频 |
| `--silence-ms` | `600` | 句间停顿 |
| `--speed` | `1.0` | 语速倍率 |
| `--max-chunk` | `180` | 单块最大字数 |
| `--voices` | — | 覆盖，如 `主持人=zf_xiaoxiao,嘉宾=zm_yunjian` |
| `--repo` | 默认模型 | 自定义 HF repo（如 v1.1-zh） |
| `--device` | `auto` | `auto/cpu/cuda` |
| `--no-en-fallback` | 开 | 关闭英文词转写（仅 v1.1-zh repo 生效） |
| `--mp3` | 关 | 用 ffmpeg 转 MP3 |
| `--dry-run` | 关 | 只解析 + QC 报告 |
| `--list-voices` | — | 打印中文声音表 |
| `--no-voice-check` | 关 | 跳过声音名校验（自定义 repo 用） |

## 支持范围与边界

- 原生中文（`lang_code='z'`，8 个官方声音）；**标准模型**下中英混排的英文词原样透传（如“AI”按字母发音），**v1.1-zh 微调版**下用 misaki[en] 真正转写（需 espeak-ng，podcast.py 会自动探测并在不可用时降级警告，不会崩溃）。
- 多语言（英/日/西等）不冲突，但需另建 pipeline 混音——本 skill 专注中文播客场景。
- 模型 Apache-2.0，可商用；全部本地运行，无 API 费用。

## 验证

用 skill 自带示例做端到端冒烟测试（已在本机验证通过：demo 72.2s / 3 声音）：

```bash
python scripts/podcast.py examples/demo_night_radio.md -o out/demo.wav
python scripts/podcast.py examples/demo_night_radio.md --dry-run   # 输出 QC 表格
# 可选：v1.1-zh 微调版（声音名 zf_001/zm_010 等）
python scripts/podcast.py examples/smoke_v11.md --repo hexgrad/Kokoro-82M-v1.1-zh --no-voice-check -o out/smoke_v11.wav
```

成功标志：WAV 生成且渲染报告显示总时长 ≈ 各句之和 + 停顿，无报错。
