"""本地开源 Qwen3-TTS 0.6B (Apache 2.0 可商用) 推理与显存安全管理模块。"""

from __future__ import annotations

import gc
import importlib.util
import subprocess
import tempfile
import threading
from pathlib import Path

DEFAULT_QWEN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
DEFAULT_QWEN_MODEL_DIR = Path("models/Qwen3-TTS-12Hz-0.6B-CustomVoice")
MIN_FREE_VRAM_GB = 3.0
IDLE_UNLOAD_SECONDS = 180.0

_lock = threading.Lock()
_model = None
_loaded_device = ""
_loaded_source = ""
_idle_timer: threading.Timer | None = None


def is_qwen_tts_installed() -> bool:
    return (
        importlib.util.find_spec("qwen_tts") is not None
        and importlib.util.find_spec("torch") is not None
        and importlib.util.find_spec("soundfile") is not None
    )


def _probe_cuda_free_gb() -> tuple[bool, float, str]:
    # 优先走轻量 nvidia-smi 查询（~10ms，避免打开设置页时阻塞加载 PyTorch）
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader,nounits"],
            text=True,
            timeout=3,
        ).strip()
        first = out.splitlines()[0]
        name, free_mib = [x.strip() for x in first.split(",", 1)]
        return True, round(float(free_mib) / 1024.0, 2), name
    except Exception:  # noqa: BLE001
        pass

    if not is_qwen_tts_installed():
        return False, 0.0, ""
    try:
        import torch

        if not torch.cuda.is_available():
            return False, 0.0, ""
        free_b, _ = torch.cuda.mem_get_info()
        name = torch.cuda.get_device_name(0)
        return True, round(free_b / (1024**3), 2), name
    except Exception:  # noqa: BLE001
        return False, 0.0, ""


def _is_model_complete(candidate: Path) -> bool:
    weights = candidate / "model.safetensors"
    tok_weights = candidate / "speech_tokenizer" / "model.safetensors"
    return (
        candidate.is_dir()
        and (candidate / "config.json").is_file()
        and weights.is_file()
        and weights.stat().st_size > 1_500_000_000
        and tok_weights.is_file()
        and tok_weights.stat().st_size > 500_000_000
    )


def resolve_model_source(model_dir: str = "") -> str:
    candidate = Path(model_dir.strip()) if model_dir.strip() else DEFAULT_QWEN_MODEL_DIR
    if _is_model_complete(candidate):
        return str(candidate.resolve())
    return DEFAULT_QWEN_MODEL_ID


def qwen_tts_status(model_dir: str = "") -> dict:
    installed = is_qwen_tts_installed()
    candidate = Path(model_dir.strip()) if model_dir.strip() else DEFAULT_QWEN_MODEL_DIR
    model_ready = _is_model_complete(candidate)
    cuda_ok, free_gb, gpu_name = _probe_cuda_free_gb()
    return {
        "installed": installed,
        "model_ready": model_ready,
        "model_dir": str(candidate),
        "loaded": _model is not None,
        "loaded_device": _loaded_device,
        "cuda_available": cuda_ok,
        "gpu_name": gpu_name,
        "vram_free_gb": free_gb,
        "license": "Apache-2.0（可商用）",
    }


def _schedule_idle_unload() -> None:
    global _idle_timer
    if _idle_timer is not None:
        _idle_timer.cancel()
    _idle_timer = threading.Timer(IDLE_UNLOAD_SECONDS, unload_qwen_tts)
    _idle_timer.daemon = True
    _idle_timer.start()


def unload_qwen_tts() -> dict:
    """释放本地 Qwen3-TTS 模型占用的显存/内存。"""
    global _model, _loaded_device, _loaded_source, _idle_timer
    with _lock:
        if _idle_timer is not None:
            _idle_timer.cancel()
            _idle_timer = None
        was_loaded = _model is not None
        _model = None
        _loaded_device = ""
        _loaded_source = ""
        gc.collect()
        if was_loaded and importlib.util.find_spec("torch") is not None:
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:  # noqa: BLE001
                pass
    return {"unloaded": was_loaded, **qwen_tts_status()}


def _pick_device(device_pref: str) -> str:
    pref = (device_pref or "auto").strip().lower()
    if pref == "cpu":
        return "cpu"
    cuda_ok, free_gb, _ = _probe_cuda_free_gb()
    if pref == "cuda":
        if not cuda_ok:
            raise RuntimeError("当前环境未检测到可用 CUDA GPU，请切换为 auto 或 cpu 模式")
        return "cuda:0"
    # auto: 仅当剩余显存充足时使用 GPU，避免挤爆正在运行的训练任务
    if cuda_ok and free_gb >= MIN_FREE_VRAM_GB:
        return "cuda:0"
    return "cpu"


def _get_model(model_dir: str, device_pref: str):
    global _model, _loaded_device, _loaded_source
    if not is_qwen_tts_installed():
        raise RuntimeError("本地 Qwen3-TTS 依赖尚未安装完成，请先安装 qwen-tts 与 PyTorch")

    source = resolve_model_source(model_dir)
    target_device = _pick_device(device_pref)

    if _model is not None and _loaded_source == source and _loaded_device == target_device:
        _schedule_idle_unload()
        return _model

    # 若切换了设备或模型目录，先释放旧实例
    if _model is not None:
        _model = None
        gc.collect()

    import torch
    from qwen_tts import Qwen3TTSModel

    dtype = torch.bfloat16 if target_device.startswith("cuda") else torch.float32
    _model = Qwen3TTSModel.from_pretrained(
        source,
        device_map=target_device,
        dtype=dtype,
    )
    _loaded_device = target_device
    _loaded_source = source
    _schedule_idle_unload()
    return _model


def synth_qwen_to_mp3(
    text: str,
    dest_mp3: Path,
    *,
    speaker: str = "Vivian",
    language: str = "Chinese",
    speed: float = 1.05,
    model_dir: str = "",
    device_pref: str = "auto",
) -> Path:
    """使用本地开源 Qwen3-TTS 0.6B CustomVoice 合成单段语音并编码为 MP3。"""
    import soundfile as sf

    clean_text = (text or "").strip()
    if not clean_text:
        raise ValueError("合成文本不能为空")

    dest_mp3.parent.mkdir(parents=True, exist_ok=True)
    clamped_speed = max(0.75, min(1.5, float(speed or 1.0)))

    with _lock:
        model = _get_model(model_dir=model_dir, device_pref=device_pref)
        wavs, sr = model.generate_custom_voice(
            text=clean_text,
            language=language or "Chinese",
            speaker=speaker or "Vivian",
        )
        _schedule_idle_unload()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = Path(tmp.name)

    try:
        sf.write(str(tmp_wav), wavs[0], int(sr))
        af_parts = []
        if abs(clamped_speed - 1.0) > 0.01:
            af_parts.append(f"atempo={clamped_speed:.3f}")
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(tmp_wav),
        ]
        if af_parts:
            cmd += ["-af", ",".join(af_parts)]
        cmd += ["-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", str(dest_mp3)]
        subprocess.run(cmd, check=True)
    finally:
        tmp_wav.unlink(missing_ok=True)

    return dest_mp3
