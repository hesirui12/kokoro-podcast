# kokoro-podcast

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.9_%7C_3.10_%7C_3.11_%7C_3.12-blue.svg)]()
[![kokoro](https://img.shields.io/badge/kokoro-%E2%89%A5_0.9.4-8A2BE2.svg)](https://pypi.org/project/kokoro/)
[![中文](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E5%8E%9F%E7%94%9F%E6%94%AF%E6%8C%81-brightgreen.svg)]()
[![TTS](https://img.shields.io/badge/TTS-Kokoro-purple.svg)](https://huggingface.co/hexgrad/Kokoro-82M)
[![本地运行](https://img.shields.io/badge/%E6%9C%AC%E5%9C%B0%E8%BF%90%E8%A1%8C-%E5%85%8D%E8%B4%B9%E5%8F%AF%E5%95%86%E7%94%A8-blue.svg)]()

规范化的 Kokoro TTS 播客生成 skill —— 用官方 python `kokoro` 包把多说话人中文脚本合成为播客音频。

```
播客脚本 .md → podcast.py → kokoro KPipeline(lang_code='z') → WAV/MP3
```

- **脚本规范**：`[说话人] 台词` + YAML frontmatter（voices 映射、speed、silence_ms）
- **中文原生**：8 个官方中文声音（zf_* / zm_*），中英混排自动转写
- **稳定输出**：自动分块规避长句抢拍、句间停顿可控、QC 渲染报告
- **零 API 成本**：Apache-2.0 模型，纯本地

## 快速开始

```bash
python -m venv .venv && .venv\Scripts\activate   # (Windows) / source .venv/bin/activate (macOS/Linux)
pip install -U kokoro "misaki[zh]" soundfile PyYAML
# Windows 另需安装 espeak-ng: https://github.com/espeak-ng/espeak-ng/releases (*.msi)

python scripts/podcast.py examples/demo_night_radio.md --dry-run   # 预览
python scripts/podcast.py examples/demo_night_radio.md -o out/demo.wav   # 合成
```

## 结构

```
kokoro-podcast/
├── SKILL.md                    # agent 使用入口（工作流 + 规范）
├── scripts/podcast.py          # 标准化渲染器（唯一入口）
├── examples/demo_night_radio.md# 中文示例脚本（主持人/嘉宾/旁白）
└── references/
    ├── voices.md               # 中文声音表 + 选角建议
    └── troubleshooting.md      # espeak-ng / 抢拍 / 混排 / 微调版等
```

详见 `SKILL.md`。
