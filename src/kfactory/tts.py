"""语音配音与逐幕精准时长测量：本地开源 Qwen3-TTS (Apache 2.0)、免费 Edge-TTS、OpenAI TTS API，及浏览器一键试听。"""

import asyncio
import hashlib
import subprocess
from pathlib import Path

import edge_tts
from openai import OpenAI

from .local_tts import synth_qwen_to_mp3
from .models import EpisodeBlueprint
from .settings import AppSettings

PREVIEW_CACHE_DIR = Path("data/voice_previews")
DEFAULT_PREVIEW_TEXT = "欢迎来到从零讲透强化学习，今天用蒙眼走迷宫，一口气讲透 MDP 与奖励折扣公式。"


def probe_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return max(1.2, float(out))


async def _edge_synth_one(text: str, dest: Path, voice: str, rate: str) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(dest))


def _openai_synth_one(text: str, dest: Path, settings: AppSettings, voice_override: str = "") -> None:
    tts = settings.tts
    api_key = tts.openai_api_key.strip() or (
        settings.text_llm.api_key.strip() if settings.text_llm.provider == "openai" else ""
    )
    if not api_key:
        raise ValueError("选择 OpenAI TTS 时请填写 OpenAI API Key")
    with OpenAI(
        api_key=api_key,
        base_url=tts.openai_base_url.strip() or "https://api.openai.com/v1",
        timeout=60,
    ) as client:
        with client.audio.speech.with_streaming_response.create(
            model=tts.openai_model.strip() or "gpt-4o-mini-tts",
            voice=(voice_override or tts.openai_voice or "nova").strip(),
            input=text,
        ) as response:
            response.stream_to_file(dest)


def synthesize_preview(
    *,
    provider: str,
    voice: str,
    text: str,
    settings: AppSettings,
    speed: float | None = None,
    edge_rate: str | None = None,
    language: str | None = None,
    device: str | None = None,
    cache_dir: Path = PREVIEW_CACHE_DIR,
) -> Path:
    """合成或读取缓存的单句音色试听 MP3。"""
    sample = (text or "").strip() or DEFAULT_PREVIEW_TEXT
    sample = sample[:140]
    prov = (provider or settings.tts.provider).strip()
    chosen_voice = (voice or "").strip()
    eff_speed = float(speed if speed is not None else settings.tts.qwen_speed)
    eff_rate = (edge_rate if edge_rate is not None else settings.tts.edge_rate) or "+5%"
    eff_lang = (language or settings.tts.qwen_language or "Chinese").strip()
    eff_dev = (device or settings.tts.qwen_device or "auto").strip()

    key_raw = f"{prov}|{chosen_voice}|{eff_speed:.2f}|{eff_rate}|{eff_lang}|{sample}"
    digest = hashlib.sha1(key_raw.encode("utf-8")).hexdigest()[:16]
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / f"{prov}_{chosen_voice}_{digest}.mp3"
    if dest.is_file() and dest.stat().st_size > 1024:
        return dest

    if prov == "local_qwen":
        synth_qwen_to_mp3(
            sample,
            dest,
            speaker=chosen_voice or settings.tts.qwen_voice or "Vivian",
            language=eff_lang,
            speed=eff_speed,
            model_dir=settings.tts.qwen_model_dir,
            device_pref=eff_dev,
        )
    elif prov == "edge":
        asyncio.run(_edge_synth_one(sample, dest, chosen_voice or settings.tts.edge_voice or "zh-CN-XiaoyiNeural", eff_rate))
    elif prov == "openai":
        _openai_synth_one(sample, dest, settings, voice_override=chosen_voice)
    else:
        raise ValueError(f"不支持的语音引擎：{prov}")

    return dest


def _fmt_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _split_subtitle_chunks(text: str, max_chars: int = 20) -> list[str]:
    raw_parts = []
    buf = ""
    for ch in text.strip():
        buf += ch
        if ch in "，。！？；：、…":
            if len(buf.strip()) >= 5:
                raw_parts.append(buf.strip().rstrip("，。；：、"))
                buf = ""
    if buf.strip():
        raw_parts.append(buf.strip().rstrip("，。；：、"))
    chunks: list[str] = []
    for part in raw_parts:
        while len(part) > max_chars:
            chunks.append(part[:max_chars])
            part = part[max_chars:]
        if part:
            chunks.append(part)
    return chunks or [text.strip()[:max_chars]]


def synthesize_narration(
    blueprint: EpisodeBlueprint,
    out_dir: Path,
    settings: AppSettings,
    *,
    max_sub_chars: int = 22,
    report=None,
) -> tuple[list[dict], Path, float]:
    """为每一幕生成独立配音 MP3，测量精准时长并生成 SRT 字幕文件。"""
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    segments: list[dict] = []
    srt_lines: list[str] = []
    cursor = 0.0
    srt_idx = 1
    pad = 0.4  # 每幕结尾自然停顿

    async def run_edge():
        for scene in blueprint.scenes:
            dest = audio_dir / f"step_{scene.step_no:02d}.mp3"
            if report:
                report("tts", f"正在用 Edge-TTS 合成第 {scene.step_no}/{len(blueprint.scenes)} 幕配音…")
            await _edge_synth_one(
                scene.narration,
                dest,
                settings.tts.edge_voice or "zh-CN-YunxiNeural",
                settings.tts.edge_rate or "+5%",
            )

    if settings.tts.provider == "local_qwen":
        speaker = settings.tts.qwen_voice or "Vivian"
        for scene in blueprint.scenes:
            dest = audio_dir / f"step_{scene.step_no:02d}.mp3"
            if report:
                report(
                    "tts",
                    f"正在用本地 Qwen3-TTS（{speaker}）合成第 {scene.step_no}/{len(blueprint.scenes)} 幕配音…",
                )
            synth_qwen_to_mp3(
                scene.narration,
                dest,
                speaker=speaker,
                language=settings.tts.qwen_language or "Chinese",
                speed=settings.tts.qwen_speed,
                model_dir=settings.tts.qwen_model_dir,
                device_pref=settings.tts.qwen_device,
            )
    elif settings.tts.provider == "edge":
        asyncio.run(run_edge())
    else:
        for scene in blueprint.scenes:
            dest = audio_dir / f"step_{scene.step_no:02d}.mp3"
            if report:
                report("tts", f"正在用 OpenAI TTS 合成第 {scene.step_no}/{len(blueprint.scenes)} 幕配音…")
            _openai_synth_one(scene.narration, dest, settings)

    for scene in blueprint.scenes:
        dest = audio_dir / f"step_{scene.step_no:02d}.mp3"
        raw_dur = max(2.2, probe_duration(dest))
        scene_dur = round(raw_dur + pad, 3)
        chunks = _split_subtitle_chunks(scene.narration, max_chars=max_sub_chars)
        total_chars = sum(len(c) for c in chunks) or 1
        t = cursor
        for chunk in chunks:
            slice_dur = raw_dur * (len(chunk) / total_chars)
            srt_lines.append(f"{srt_idx}\n{_fmt_srt_time(t)} --> {_fmt_srt_time(t + slice_dur)}\n{chunk}\n")
            t += slice_dur
            srt_idx += 1
        segments.append(
            {
                "step_no": scene.step_no,
                "audio_file": str(dest),
                "raw_duration": raw_dur,
                "duration": scene_dur,
                "start": round(cursor, 3),
                "end": round(cursor + scene_dur, 3),
            }
        )
        cursor += scene_dur

    srt_path = audio_dir / "subtitles.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    return segments, srt_path, round(cursor, 2)
