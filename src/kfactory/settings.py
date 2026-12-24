"""网页端可配置的模型、API 与配音设置，持久化在 config/settings.json。"""

import json
import shutil
from pathlib import Path
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, Field

CONFIG_PATH = Path("config/settings.json")

TEXT_PRESETS = {
    "deepseek": {
        "label": "DeepSeek 官方",
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-flash", "deepseek-v4-pro", "deepseek-chat", "deepseek-reasoner"],
    },
    "openai": {
        "label": "OpenAI / ChatGPT",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4.1", "gpt-4.1-mini", "gpt-4o", "o4-mini"],
    },
    "custom": {
        "label": "自定义 OpenAI 兼容中转",
        "base_url": "",
        "models": [],
    },
}

IMAGE_MODELS = ["gpt-image-1", "gpt-image-1-mini", "dall-e-3"]

QWEN_VOICES = [
    {
        "id": "Vivian",
        "name": "维维安 · 清脆倔强二次元少女",
        "tag": "推荐 · 最像 Teto 爽朗感",
        "lang": "原生中文 + 英文术语",
        "desc": "声线清亮有弹性，带一点机灵倔强感，讲硬核算法不闷且辨识度极高。",
    },
    {
        "id": "Ono_Anna",
        "name": "小野杏奈 · 日系元气灵动少女",
        "tag": "日系二次元萌系",
        "lang": "日系声线 · 跨语中文",
        "desc": "轻快活泼的二次元幼驯染声线，说中文自带可爱日系二次元反差感。",
    },
    {
        "id": "Serena",
        "name": "赛琳娜 · 温润知性小姐姐",
        "tag": "清晰耐听",
        "lang": "原生中文 + 英文术语",
        "desc": "语调柔和清晰，适合深度长文与系统合集长时间收听。",
    },
    {
        "id": "Sohee",
        "name": "素熙 · 轻快甜润女声",
        "tag": "清新自然",
        "lang": "轻快甜美 · 跨语中文",
        "desc": "音色干净轻盈、节奏感舒服，适合科普类短视频。",
    },
    {
        "id": "Dylan",
        "name": "迪伦 · 爽朗少年男声",
        "tag": "技术 UP 主风格",
        "lang": "原生中文 + 英文术语",
        "desc": "年轻有朝气的少年感男声，像 B 站理工科硬核教程主讲。",
    },
    {
        "id": "Eric",
        "name": "艾瑞克 · 活泼川渝青年",
        "tag": "轻松带梗",
        "lang": "原生中文",
        "desc": "语调带一点自然松弛的口语起伏，适合轻松拆解概念。",
    },
    {
        "id": "Uncle_Fu",
        "name": "福叔 · 沉稳醇厚男声",
        "tag": "纪录片质感",
        "lang": "原生中文 + 英文术语",
        "desc": "低沉稳重有说服力，类似 3Blue1Brown 式沉稳科普旁白。",
    },
    {
        "id": "Ryan",
        "name": "莱恩 · 磁性双语男声",
        "tag": "中英双语",
        "lang": "英文母语 · 跨语中文",
        "desc": "英文术语发音非常地道，适合偏国际化双语内容。",
    },
    {
        "id": "Aiden",
        "name": "艾登 · 清爽青年男声",
        "tag": "中英双语",
        "lang": "英文母语 · 跨语中文",
        "desc": "轻快干净的英文青年音色，可跨语言播报中文。",
    },
]

EDGE_VOICES = [
    {
        "id": "zh-CN-XiaoyiNeural",
        "name": "晓伊 · 轻快灵动二次元感女声",
        "tag": "元气女声 · 免费",
        "lang": "中文普通话",
        "label": "晓伊 · 轻快灵动女声（二次元感）",
        "desc": "免费云端里最轻快清脆的女声，适合科普短视频。",
    },
    {
        "id": "zh-CN-YunxiNeural",
        "name": "云希 · 温润知性男声",
        "tag": "经典科普 · 免费",
        "lang": "中文普通话",
        "label": "云希 · 温润知性男声（推荐科普）",
        "desc": "吐字清晰稳健，念公式与专业术语非常稳。",
    },
    {
        "id": "zh-CN-XiaoxiaoNeural",
        "name": "晓晓 · 亲和自然女声",
        "tag": "亲和通俗 · 免费",
        "lang": "中文普通话",
        "label": "晓晓 · 亲和自然女声（推荐通俗讲解）",
        "desc": "自然流畅的大众科普女声，长时间听不累。",
    },
    {
        "id": "zh-TW-HsiaoChenNeural",
        "name": "晓臻 · 清甜软萌女声",
        "tag": "清甜风格 · 免费",
        "lang": "台湾腔中文",
        "label": "晓臻 · 清甜软萌女声",
        "desc": "带一点温柔软糯语调，听感清新有区分度。",
    },
    {
        "id": "zh-CN-YunyangNeural",
        "name": "云扬 · 沉稳深度男声",
        "tag": "专业播音 · 免费",
        "lang": "中文普通话",
        "label": "云扬 · 沉稳深度男声",
        "desc": "新闻播报级清晰度，适合硬核深度专栏。",
    },
    {
        "id": "zh-CN-YunjianNeural",
        "name": "云健 · 磁性故事男声",
        "tag": "磁性解说 · 免费",
        "lang": "中文普通话",
        "label": "云健 · 磁性故事男声",
        "desc": "有节奏张力的解说音色，适合讲 AI 发展史。",
    },
]

OPENAI_VOICES = [
    {"id": "nova", "name": "Nova · 清亮活力女声", "tag": "OpenAI", "lang": "多语言", "desc": "清脆有活力，中英混排表现极佳。"},
    {"id": "shimmer", "name": "Shimmer · 柔和知性女声", "tag": "OpenAI", "lang": "多语言", "desc": "温柔平滑，适合娓娓道来式讲解。"},
    {"id": "sage", "name": "Sage · 冷静理性解说", "tag": "OpenAI", "lang": "多语言", "desc": "克制理性，适合数学推导。"},
    {"id": "alloy", "name": "Alloy · 均衡中性音色", "tag": "OpenAI", "lang": "多语言", "desc": "通用自然的中性解说音色。"},
    {"id": "echo", "name": "Echo · 清澈男声", "tag": "OpenAI", "lang": "多语言", "desc": "年轻干净的男声解说。"},
    {"id": "onyx", "name": "Onyx · 沉稳低音男声", "tag": "OpenAI", "lang": "多语言", "desc": "厚重磁性，适合开篇定调。"},
]


def detect_chromium() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return ""


class TextLLMSettings(BaseModel):
    provider: Literal["deepseek", "openai", "custom"] = "deepseek"
    base_url: str = "https://api.deepseek.com/v1"
    api_key: str = ""
    model: str = "deepseek-flash"
    reasoning_effort: Literal["", "low", "medium", "high"] = "medium"
    max_tokens: int = Field(default=8192, ge=1024, le=32768)
    json_mode: bool = True


class ImageSettings(BaseModel):
    enabled: bool = False  # False = 免费本地手绘引擎预览；True = 混合路线（关键类比幕调用生图 API）
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-image-1"
    quality: Literal["low", "medium", "high"] = "medium"
    max_illustrations: int = Field(default=3, ge=1, le=6)


class TTSSettings(BaseModel):
    provider: Literal["local_qwen", "edge", "openai"] = "local_qwen"
    qwen_voice: str = "Vivian"
    qwen_language: str = "Chinese"
    qwen_speed: float = Field(default=1.05, ge=0.75, le=1.5)
    qwen_device: Literal["auto", "cuda", "cpu"] = "auto"
    qwen_model_dir: str = "models/Qwen3-TTS-12Hz-0.6B-CustomVoice"
    edge_voice: str = "zh-CN-YunxiNeural"
    edge_rate: str = "+5%"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini-tts"
    openai_voice: str = "nova"


class AppSettings(BaseModel):
    brand_name: str = "AI 底层图解"
    author_name: str = "DeepCraft 合集"
    default_aspect: Literal["16:9", "9:16"] = "16:9"
    chromium_path: str = Field(default_factory=detect_chromium)
    text_llm: TextLLMSettings = Field(default_factory=TextLLMSettings)
    image_api: ImageSettings = Field(default_factory=ImageSettings)
    tts: TTSSettings = Field(default_factory=TTSSettings)


def load_settings(path: Path = CONFIG_PATH) -> AppSettings:
    if not path.is_file():
        cfg = AppSettings()
        save_settings(cfg, path)
        return cfg
    raw = json.loads(path.read_text(encoding="utf-8"))
    cfg = AppSettings.model_validate(raw)
    if not cfg.chromium_path:
        cfg.chromium_path = detect_chromium()
    return cfg


def save_settings(cfg: AppSettings, path: Path = CONFIG_PATH) -> AppSettings:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    return cfg


def mask_key(key: str) -> str:
    s = (key or "").strip()
    if len(s) <= 10:
        return "*" * len(s) if s else ""
    return f"{s[:5]}...{s[-4:]}"


def test_text_llm(base_url: str, api_key: str, model: str, reasoning_effort: str = "") -> dict:
    if not api_key.strip():
        raise ValueError("请先填写 API Key")
    if not model.strip():
        raise ValueError("请先选择或输入模型名称")
    options: dict = {"max_tokens": 128}
    if reasoning_effort:
        options["reasoning_effort"] = reasoning_effort
    with OpenAI(api_key=api_key.strip(), base_url=base_url.strip() or "https://api.openai.com/v1", timeout=30) as client:
        res = client.chat.completions.create(
            model=model.strip(),
            messages=[{"role": "user", "content": "只回复 OK 两个字母"}],
            **options,
        )
    reply = (res.choices[0].message.content or "").strip() if res.choices else ""
    return {"ok": True, "model": res.model or model, "reply": reply or "OK"}


def list_remote_models(base_url: str, api_key: str) -> list[str]:
    if not api_key.strip():
        raise ValueError("请先填写 API Key 再拉取模型列表")
    with OpenAI(api_key=api_key.strip(), base_url=base_url.strip() or "https://api.openai.com/v1", timeout=20) as client:
        models = client.models.list()
    ids = sorted({m.id for m in models.data if getattr(m, "id", None)})
    return ids
