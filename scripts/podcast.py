#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kokoro-podcast — 规范化的 Kokoro TTS 播客渲染器（原生支持中文）

A standardized podcast renderer built on the official `kokoro` Python package.
Multi-speaker dialogue scripts (markdown + speaker tags) are synthesized with
Kokoro Mandarin-Chinese voices (lang_code='z'), chunked to stay inside the
model's "goldilocks" token range, joined with configurable silence, and
exported as a single WAV (optionally MP3 via ffmpeg).

Usage:
    python podcast.py script.md -o out.wav
    python podcast.py script.md --dry-run          # parse + QC report only
    python podcast.py --list-voices                # print the zh voice table
    python podcast.py script.md --voices 主持人=zf_xiaoxiao,嘉宾=zm_yunjian

Script format (see SKILL.md for the full spec):
    ---
    title: 深夜电台
    default_voice: zf_xiaoxiao
    voices:
      主持人: zf_xiaoxiao
      嘉宾: zm_yunjian
    speed: 1.0
    silence_ms: 600
    ---
    [主持人] 大家好，欢迎收听本期节目。
    [嘉宾] 谢谢邀请。
    [旁白] 就这样，本期节目结束了。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

try:
    import yaml
except ImportError:
    yaml = None

SAMPLE_RATE = 24000

# Official Mandarin-Chinese voices (hexgrad/Kokoro-82M, lang_code='z').
# Reference: https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md
ZH_VOICES = {
    "zf_xiaobei": "小北 (女)",
    "zf_xiaoni": "小尼 (女)",
    "zf_xiaoxiao": "小小 (女)",
    "zf_xiaoyi": "小易 (女)",
    "zm_yunjian": "云健 (男)",
    "zm_yunxi": "云希 (男)",
    "zm_yunxia": "云夏 (男)",
    "zm_yunyang": "云扬 (男)",
}

_PUNCT_SPLIT = re.compile(r"(?<=[，。！？；：、])")


def chunk_text(text: str, max_chars: int = 180) -> list[str]:
    """Split speech into model-friendly chunks at punctuation boundaries.

    Kokoro voices perform best on ~100-200 tokens and rush on long
    utterances (>400 tokens). Chunking at Chinese punctuation is the
    standardized mitigation (keeps speed=1.0 predictable).
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    pieces = [p for p in _PUNCT_SPLIT.split(text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for piece in pieces:
        if buf and len(buf) + len(piece) > max_chars:
            chunks.append(buf)
            buf = ""
        buf += piece
    if buf:
        chunks.append(buf)
    # hard split any single piece still over the limit
    final: list[str] = []
    for c in chunks:
        while len(c) > max_chars:
            final.append(c[:max_chars])
            c = c[max_chars:]
        final.append(c)
    return [c for c in final if c.strip()]


def parse_script(text: str) -> tuple[dict, list[tuple[str, str]]]:
    """Parse the standardized script format -> (frontmatter, [(speaker, text)])."""
    fm: dict = {}
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            fm_text, body = parts[1], parts[2]
            if yaml is not None:
                loaded = yaml.safe_load(fm_text) or {}
                fm = loaded if isinstance(loaded, dict) else {}
            else:
                for line in fm_text.splitlines():
                    line = line.strip()
                    if ":" in line:
                        k, v = line.split(":", 1)
                        fm[k.strip()] = v.strip()

    turns: list[tuple[str, str]] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^\[([^\[\]]+)\]\s*(.*)$", line)
        if m:
            speaker = m.group(1).strip()
            speech = m.group(2).strip()
            if speech:
                turns.append((speaker, speech))
    return fm, turns


def resolve_voices(fm: dict, cli_voices: str) -> tuple[dict[str, str], str]:
    """Merge frontmatter + CLI voice assignments; returns (speaker->voice, default)."""
    voices: dict[str, str] = {}
    if isinstance(fm.get("voices"), dict):
        voices.update({str(k): str(v) for k, v in fm["voices"].items()})
    if cli_voices:
        for pair in cli_voices.split(","):
            if "=" in pair:
                name, vid = pair.split("=", 1)
                voices[name.strip()] = vid.strip()
    default = str(fm.get("default_voice", ""))
    return voices, default


def validate_voices(voices: dict[str, str], default: str, turns, strict: bool = True) -> list[str]:
    errors = []
    for speaker, _ in turns:
        vid = voices.get(speaker, default)
        if not vid:
            errors.append(
                f"说话人「{speaker}」没有分配声音：请在 frontmatter 的 voices 中指定，"
                f"或用 --voices {speaker}=<voice> 覆盖（可用：{', '.join(ZH_VOICES)}）"
            )
        elif strict and vid not in ZH_VOICES:
            errors.append(
                f"说话人「{speaker}」的声音 {vid} 不在默认中文声音表中（{', '.join(ZH_VOICES)}）。"
                f"如使用自定义 repo 可加 --no-voice-check 跳过。"
            )
    return errors


def ensure_espeak_data() -> None:
    """Point espeak-ng.dll at bundled espeak-ng-data when nothing else is configured.

    On Windows, the espeakng-loader wheel ships espeak-ng.dll + espeak-ng-data,
    but the dll's compiled-in data path is the CI build dir and fails unless
    ESPEAK_DATA_PATH points at real data. No-op when the user has a system
    espeak-ng install (env already set) or when espeakng_loader is absent.
    """
    if os.environ.get("ESPEAK_DATA_PATH") or os.environ.get("ESPEAKNG_DATA_PATH"):
        return
    try:
        import espeakng_loader
        data = Path(espeakng_loader.__file__).parent / "espeak-ng-data"
        if (data / "phontab").exists():
            os.environ["ESPEAK_DATA_PATH"] = str(data)
    except Exception:
        pass


def en_fallback_available() -> bool:
    """Probe whether the English G2P (espeak-ng) can initialize.

    A broken/missing espeak-ng can kill the process inside the C layer
    (espeak_Initialize aborts), which no Python try/except can catch. So we
    probe in a throwaway subprocess and only enable the English pipeline when
    it provably works.
    """
    code = (
        "from kokoro import KPipeline\n"
        "KPipeline(lang_code='a', repo_id=None, model=False)\n"
        "print('ESPEAK_OK')\n"
    )
    try:
        r = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, timeout=300, check=False,
        )
        return r.returncode == 0 and b"ESPEAK_OK" in r.stdout
    except Exception:
        return False


def build_pipeline(repo: str | None, device: str, en_fallback: bool, needs_en: bool):
    """Construct the Kokoro zh pipeline (+ English G2P fallback when needed).

    The English fallback (en_callable) is only actually consumed by the
    v1.1-zh frontend G2P. The standard Kokoro-82M zh pipeline (legacy G2P)
    passes English tokens through raw and never calls it, so we skip building
    it there entirely — it would only risk a C-level crash on machines with a
    broken espeak-ng.
    """
    from kokoro import KPipeline

    en_pipeline = None
    if en_fallback and needs_en:
        if en_fallback_available():
            en_pipeline = KPipeline(lang_code="a", repo_id=repo, model=False)
        else:
            print("警告: espeak-ng 不可用，英文词将无法正确转写（安装方法见 "
                  "references/troubleshooting.md）。继续合成……", file=sys.stderr)

    def en_callable(text: str) -> str:
        if en_pipeline is None:
            return ""
        try:
            return next(en_pipeline(text)).phonemes
        except Exception:
            return ""

    pipeline = KPipeline(lang_code="z", repo_id=repo, en_callable=en_callable)
    return pipeline


def to_np(audio) -> np.ndarray:
    if hasattr(audio, "detach"):  # torch tensor
        audio = audio.detach().cpu()
    arr = np.asarray(audio, dtype=np.float32)
    return arr.reshape(-1)


def render_turn(pipeline, speech: str, voice: str, speed: float, max_chunk: int) -> np.ndarray:
    segs: list[np.ndarray] = []
    for chunk in chunk_text(speech, max_chars=max_chunk):
        for _gs, _ps, audio in pipeline(chunk, voice=voice, speed=speed):
            segs.append(to_np(audio))
    if not segs:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(segs)


def qc_table(turns, chunks_meta, durations, total_secs: float) -> str:
    lines = ["# 渲染报告", f"总时长: {total_secs:.1f}s ({total_secs/60:.1f}min)"]
    lines.append(f"{'#':<3} {'说话人':<10} {'字数':<6} {'分块':<5} {'音频(s)':<9}")
    for i, ((sp, text), meta, dur) in enumerate(zip(turns, chunks_meta, durations)):
        lines.append(f"{i+1:<3} {sp:<10} {len(text):<6} {meta['chunks']:<5} {dur:<9.2f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    # Never crash on legacy consoles (e.g. Windows GBK): replace unencodable chars.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(
        prog="podcast.py",
        description="Standardized Kokoro TTS podcast renderer (Chinese-first).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("script", nargs="?", help="path to the .md script (standardized format)")
    ap.add_argument("-o", "--output", default="podcast.wav", help="output audio file (.wav)")
    ap.add_argument("--silence-ms", type=int, default=600, help="silence between turns, ms")
    ap.add_argument("--speed", type=float, default=1.0, help="speech speed multiplier")
    ap.add_argument("--max-chunk", type=int, default=180, help="max chars per TTS chunk")
    ap.add_argument("--voices", default="", help="CLI override, e.g. 主持人=zf_xiaoxiao,嘉宾=zm_yunjian")
    ap.add_argument("--repo", default=None, help="override HF repo (e.g. hexgrad/Kokoro-82M-v1.1-zh)")
    ap.add_argument("--device", default="auto", help="auto|cpu|cuda")
    ap.add_argument("--en-fallback", action="store_true", default=True,
                    help="转写中文中的英文词（仅对 v1.1-zh repo 生效；标准 Kokoro-82M 中文管线会原样透传英文）")
    ap.add_argument("--no-en-fallback", dest="en_fallback", action="store_false")
    ap.add_argument("--no-voice-check", action="store_true", help="skip voice-id validation")
    ap.add_argument("--mp3", action="store_true", help="also convert to MP3 via ffmpeg if present")
    ap.add_argument("--dry-run", action="store_true", help="parse + QC report only, no synthesis")
    ap.add_argument("--list-voices", action="store_true", help="print the zh voice table and exit")
    args = ap.parse_args(argv)

    if args.list_voices:
        print("Kokoro 中文声音表（lang_code='z'）:")
        for vid, label in ZH_VOICES.items():
            print(f"  {vid:<14} {label}")
        return 0

    if not args.script:
        ap.error("script 参数必填（或使用 --list-voices）")

    script_path = Path(args.script)
    if not script_path.exists():
        print(f"错误: 脚本文件不存在: {script_path}", file=sys.stderr)
        return 2

    fm, turns = parse_script(script_path.read_text(encoding="utf-8"))
    if not turns:
        print("错误: 脚本中没有台词（需要 [说话人] 台词 格式）", file=sys.stderr)
        return 2

    voices, default = resolve_voices(fm, args.voices)

    if not args.no_voice_check:
        errors = validate_voices(voices, default, turns)
        if errors:
            for e in errors:
                print(f"错误: {e}", file=sys.stderr)
            return 2

    chunks_meta = []
    for sp, speech in turns:
        chunks_meta.append({"chunks": len(chunk_text(speech, args.max_chunk))})
    if args.dry_run:
        total = sum(len(sp) for _, sp in turns)
        print(f"脚本: {script_path.name} | 说话人: {sorted({s for s, _ in turns})} | 台词: {len(turns)} | 总字数: {total}")
        print(qc_table(turns, chunks_meta, [0.0] * len(turns), 0.0))
        print("（--dry-run：未合成音频）")
        return 0

    # ---- synthesis ----
    if args.device == "auto":
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device

    print(f"[1/3] 加载 Kokoro 中文管线 (device={device}, repo={args.repo or 'default'}) ...", flush=True)
    ensure_espeak_data()
    latin_present = any(re.search(r"[A-Za-z]", sp) for _, sp in turns)
    # en_callable is only consumed by the v1.1-zh frontend; the standard
    # Kokoro-82M zh G2P passes English through raw and never calls it.
    needs_en = args.en_fallback and latin_present and bool(args.repo) and "v1.1" in args.repo
    pipeline = build_pipeline(args.repo, device, args.en_fallback, needs_en)

    print(f"[2/3] 合成 {len(turns)} 句台词 ...", flush=True)
    durations: list[float] = []
    audios: list[np.ndarray] = []
    silence = np.zeros(int(args.silence_ms / 1000 * SAMPLE_RATE), dtype=np.float32)
    for i, (sp, speech) in enumerate(turns, 1):
        voice = voices.get(sp, default)
        seg = render_turn(pipeline, speech, voice, args.speed, args.max_chunk)
        dur = len(seg) / SAMPLE_RATE
        durations.append(dur)
        if audios:
            audios.append(silence)
        audios.append(seg)
        print(f"    {i}/{len(turns)} {sp:<8} {len(speech):<5}字  {dur:6.2f}s  ({voice})", flush=True)

    wav = np.concatenate(audios) if len(audios) > 1 else (audios[0] if audios else np.zeros(0, dtype=np.float32))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    import soundfile as sf
    sf.write(out, wav, SAMPLE_RATE)
    total_secs = len(wav) / SAMPLE_RATE

    print(f"[3/3] 输出: {out} ({total_secs:.1f}s)")
    print()
    print(qc_table(turns, chunks_meta, durations, total_secs))

    if args.mp3:
        ff = shutil.which("ffmpeg")
        if ff:
            mp3 = out.with_suffix(".mp3")
            subprocess.run([ff, "-y", "-i", str(out), "-codec:a", "libmp3lame", "-q:a", "2", str(mp3)],
                           check=True, capture_output=True)
            print(f"MP3: {mp3}")
        else:
            print("提示: 未找到 ffmpeg，跳过 MP3 转换。", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
