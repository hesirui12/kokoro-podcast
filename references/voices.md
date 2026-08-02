# Kokoro 中文声音表（lang_code='z'）

[![Python](https://img.shields.io/badge/Python-3.9_%7C_3.10_%7C_3.11_%7C_3.12-blue.svg)]() [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

来源：<https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md>（官方 VOICES.md）

| 声音 ID | 性别 | 中文名 | 备注 |
| --- | --- | --- | --- |
| `zf_xiaobei` | 🚺 | 小北 | 女声 |
| `zf_xiaoni` | 🚺 | 小尼 | 女声 |
| `zf_xiaoxiao` | 🚺 | 小小 | 女声 |
| `zf_xiaoyi` | 🚺 | 小易 | 女声 |
| `zm_yunjian` | 🚹 | 云健 | 男声 |
| `zm_yunxi` | 🚹 | 云希 | 男声 |
| `zm_yunxia` | 🚹 | 云夏 | 男声 |
| `zm_yunyang` | 🚹 | 云扬 | 男声 |

## 选角建议（播客场景）

- **主持人 / 旁白**：`zf_xiaoxiao`（女，亲和）、`zm_yunxi`（男，沉稳）
- **嘉宾（与主持人区分）**：选一个与主持人性别/音色相反或不同的声音，例如主持人 `zf_xiaoxiao` → 嘉宾 `zm_yunjian`，天然产生对话感。
- 双主持人节目：`zf_xiaoni` + `zm_yunyang`。

## 质量说明（官方）

- 中文总训练数据约 **H hours**（个位数到十几小时量级），声音评级多为 C/D 档——中文是 Kokoro 的新增语言，音质上限低于美式英语（`af_bella` 等 A 档声音）。
- **最优区间**：每段 100–200 token 效果最好。短于 10–20 token 会偏弱；超过 ~400 token 会“抢拍/语速失控”。本 skill 的 `--max-chunk 180` 默认分块正是为规避该问题。
- 中英混排：标准模型下英文词原样透传（如 “AI” 按字母发音）；使用 v1.1-zh 微调版时由 `en_callable`（misaki[en]）真正转写（需 espeak-ng，podcast.py 自动探测降级）。

## 自定义模型（可选进阶）

- `hexgrad/Kokoro-82M-v1.1-zh`：更新的中文微调版，声音命名不同（如 `zf_001`、`zm_010`），需配合官方 `make_zh.py` 的 `KModel` 加载方式使用，见 `references/troubleshooting.md`。
- 其他语言（英 `a`/英式 `b`/日 `j`/西 `e` 等）与本 skill 的中文管线不冲突，可另建 pipeline 混音。
