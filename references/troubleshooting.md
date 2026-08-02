# 故障排查

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT) [![中文](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E5%8E%9F%E7%94%9F%E6%94%AF%E6%8C%81-brightgreen.svg)]()

## 1. 安装

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -U kokoro "misaki[zh]" soundfile PyYAML
```

- `misaki[zh]` 是中文 G2P（字转音素）依赖，**必须**显式安装，否则 `KPipeline(lang_code='z')` 会报缺少 `zh` 支持。
- `misaki[en]` 由 `kokoro` 自动携带，用于中文文本里的英文单词转写。
- `PyYAML` 用于解析脚本 frontmatter。

## 2. espeak-ng（仅中英混排 + v1.1-zh 需要）

纯中文合成**不需要** espeak-ng。只有使用 v1.1-zh 微调版并含英文词时才需要：

1. 打开 <https://github.com/espeak-ng/espeak-ng/releases>
2. 下载最新 `*.msi`（如 `espeak-ng-...-x64.msi`）并运行安装。
3. 重启终端后验证：`espeak-ng --version`

macOS：`brew install espeak-ng`；Linux：`apt-get install espeak-ng`。安装后如仍报错，检查 `PATH` 是否包含 espeak-ng 可执行文件。

> 提示：Windows 下若 espeak-ng 数据目录路径含中文（如 `C:/Users/…/夜间巡航/…`），DLL 在 GBK 代码页下可能无法打开 `espeak-ng-data/phontab` 并直接终止进程（C 层错误，Python 无法捕获）。podcast.py 已用子进程探测规避：探测失败时自动跳过英文转写并警告，不会崩溃。若需英文转写，请将项目放在纯 ASCII 路径或安装系统级 espeak-ng。

## 3. 首次运行下载模型

首次合成会自动从 Hugging Face 下载 `hexgrad/Kokoro-82M`（约 330MB，含 8 个中文声音）。下载慢或被墙时：

```bash
# 设置镜像（国内常用）
export HF_ENDPOINT=https://hf-mirror.com
```

## 4. 中文语速“抢拍 / 语速失控”

中文模型在长文本（>400 token）上会明显抢拍。本 skill 已用 `--max-chunk`（默认 180 字）在标点处分块缓解。如果单句仍偏快：

- 降低语速：`--speed 0.9` 或 `--speed 0.85`（官方 `make_zh.py` 对长句使用 0.8–1.0 的递减曲线）。
- 或调小分块：`--max-chunk 120`。

## 5. 短句偏弱 / 含糊

少于 10–20 token 的短句（如「好。」）音质偏弱。标准化做法：把相邻短句合并为一句再渲染（本 skill 的 demo 脚本已把短句写成完整台词）。

## 6. 中英混排

- **标准模型（hexgrad/Kokoro-82M）**：中文管线（legacy G2P）不使用 espeak / en_callable，英文词会原样透传给模型（如 “AI” 会按字母发音）。偶尔混入常见英文缩写可用；追求完美发音请用 v1.1-zh。
- **v1.1-zh 微调版**：frontend G2P 真正调用 `en_callable`（misaki[en]）转写英文词，因此需要可用的 espeak-ng。podcast.py 会先用子进程探测 espeak-ng 能否初始化：不可用时打印警告并降级（英文词变为未知音素），**不会崩溃**。
- 探测失败想强制关闭转写：`--no-en-fallback`。

## 7. 显存/内存不足

- 默认 `--device auto`：有 CUDA 用 GPU，否则 CPU。CPU 渲染 1 分钟音频约需几十秒到几分钟。
- 内存不足时减小 `--max-chunk`，并避免同时开多个进程。
- 强制 CPU：`--device cpu`。

## 8. Python 版本

kokoro 官方支持 Python 3.9–3.12（PyPI 元数据）；3.13 可能遇到依赖编译问题，建议用 3.12 或更低。

## 9. 使用 v1.1-zh 微调版

声音命名不同（`zf_001`/`zm_010` 等），官方加载方式（`KModel` + 显式 model 注入）：

```python
from kokoro import KModel, KPipeline
import torch

REPO = "hexgrad/Kokoro-82M-v1.1-zh"
device = "cuda" if torch.cuda.is_available() else "cpu"
model = KModel(repo_id=REPO).to(device).eval()
en_pipeline = KPipeline(lang_code="a", repo_id=REPO, model=False)
def en_callable(t):
    return next(en_pipeline(t)).phonemes
zh = KPipeline(lang_code="z", repo_id=REPO, model=model, en_callable=en_callable)
gen = zh("你好，世界。", voice="zf_001", speed=1.0)
```

对应 `podcast.py --repo hexgrad/Kokoro-82M-v1.1-zh --no-voice-check --voices 主持人=zf_001,嘉宾=zm_010`。
