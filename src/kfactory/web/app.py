"""AI 硬核知识合集工坊 FastAPI 本地服务（默认端口 8100）。"""

import json
import shutil
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..curriculum import plan_custom_series, seed_builtin_series
from ..local_tts import qwen_tts_status, unload_qwen_tts
from ..models import EpisodeBlueprint, SeriesDomain, VideoAspect
from ..pipeline import OUTPUTS_ROOT, rerender_episode_project, run_episode_pipeline
from ..publisher import render_article_markdown, render_wechat_html
from ..settings import (
    EDGE_VOICES,
    OPENAI_VOICES,
    QWEN_VOICES,
    TEXT_PRESETS,
    AppSettings,
    list_remote_models,
    load_settings,
    mask_key,
    save_settings,
    test_text_llm,
)
from ..tts import DEFAULT_PREVIEW_TEXT, PREVIEW_CACHE_DIR, probe_duration, synthesize_preview
from ..storage import (
    TZ,
    add_episode,
    delete_episode,
    delete_project_record,
    delete_series,
    get_series,
    list_projects,
    list_series,
    update_episode,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    OUTPUTS_ROOT.mkdir(parents=True, exist_ok=True)
    if not list_series():
        seed_builtin_series()
    load_settings()
    yield


app = FastAPI(title="DeepCraft · AI 硬核知识合集工坊", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)


@app.exception_handler(ValueError)
@app.exception_handler(RuntimeError)
async def handle_domain_error(_, exc: Exception):
    return JSONResponse({"detail": str(exc)}, status_code=422)


class JobState(BaseModel):
    id: str
    status: Literal["running", "success", "failed"] = "running"
    stage: str = "prepare"
    logs: list[str] = Field(default_factory=list)
    project_id: str | None = None
    error: str = ""


active_job: JobState | None = None


class PlanSeriesReq(BaseModel):
    topic: str = Field(min_length=2, max_length=80)
    domain: SeriesDomain = "强化学习"
    episode_count: int = Field(default=10, ge=3, le=25)


class EpisodeCreateReq(BaseModel):
    ep_no: int = Field(ge=1, le=99)
    title: str = Field(min_length=2, max_length=80)
    core_concept: str = Field(default="", max_length=60)
    intuition_analogy: str = Field(default="", max_length=200)
    key_formula: str = Field(default="", max_length=120)
    prerequisites: str = Field(default="", max_length=120)


class EpisodeUpdateReq(BaseModel):
    title: str | None = None
    core_concept: str | None = None
    intuition_analogy: str | None = None
    key_formula: str | None = None
    prerequisites: str | None = None


class RunReq(BaseModel):
    episode_id: int | None = None
    custom_title: str = Field(default="", max_length=80)
    domain: SeriesDomain = "强化学习"
    extra_note: str = Field(default="", max_length=240)
    aspect: VideoAspect | None = None
    make_cards: bool = True
    make_video: bool = True
    mock: bool = False


class RerenderReq(BaseModel):
    blueprint: EpisodeBlueprint
    aspect: VideoAspect = "16:9"
    rebuild_cards: bool = True
    rebuild_video: bool = False


class SettingsUpdate(BaseModel):
    brand_name: str
    author_name: str
    default_aspect: VideoAspect = "16:9"
    chromium_path: str = ""
    text_llm: dict
    image_api: dict | None = None
    tts: dict


class TestLLMReq(BaseModel):
    base_url: str
    api_key: str = ""
    model: str
    reasoning_effort: str = ""


class ListModelsReq(BaseModel):
    base_url: str
    api_key: str = ""


class TTSPreviewReq(BaseModel):
    provider: Literal["local_qwen", "edge", "openai"] = "local_qwen"
    voice: str = Field(min_length=1, max_length=64)
    text: str = Field(default=DEFAULT_PREVIEW_TEXT, max_length=160)
    speed: float | None = Field(default=None, ge=0.75, le=1.5)
    edge_rate: str | None = None
    language: str | None = None
    device: Literal["auto", "cuda", "cpu"] | None = None


class QuickVoiceReq(BaseModel):
    provider: Literal["local_qwen", "edge", "openai"]
    voice: str = Field(min_length=1, max_length=64)
    speed: float | None = Field(default=None, ge=0.75, le=1.5)
    edge_rate: str | None = None


def _voice_label(provider: str, voice_id: str) -> str:
    catalog = QWEN_VOICES if provider == "local_qwen" else EDGE_VOICES if provider == "edge" else OPENAI_VOICES
    for item in catalog:
        if item["id"] == voice_id:
            return item["name"]
    return voice_id


def _public_settings(cfg: AppSettings) -> dict:
    data = cfg.model_dump()
    data["text_llm"]["api_key_masked"] = mask_key(cfg.text_llm.api_key)
    data["text_llm"]["has_api_key"] = bool(cfg.text_llm.api_key.strip())
    data["text_llm"]["api_key"] = ""

    data["tts"]["openai_api_key_masked"] = mask_key(cfg.tts.openai_api_key)
    data["tts"]["has_openai_api_key"] = bool(cfg.tts.openai_api_key.strip())
    data["tts"]["openai_api_key"] = ""
    return data


@app.get("/api/overview")
def overview():
    cfg = load_settings()
    all_series = list_series()
    projects = list_projects()
    active_voice = (
        cfg.tts.qwen_voice
        if cfg.tts.provider == "local_qwen"
        else cfg.tts.edge_voice
        if cfg.tts.provider == "edge"
        else cfg.tts.openai_voice
    )
    return {
        "brand_name": cfg.brand_name,
        "default_aspect": cfg.default_aspect,
        "series_total": len(all_series),
        "episode_total": sum(s["total_eps"] for s in all_series),
        "episode_done": sum(s["done_eps"] for s in all_series),
        "project_total": len(projects),
        "text_provider": cfg.text_llm.provider,
        "text_model": cfg.text_llm.model,
        "has_text_key": bool(cfg.text_llm.api_key.strip()),
        "tts_provider": cfg.tts.provider,
        "tts_voice": active_voice,
        "tts_voice_label": _voice_label(cfg.tts.provider, active_voice),
    }


@app.get("/api/settings")
def get_settings_api():
    cfg = load_settings()
    return {
        "settings": _public_settings(cfg),
        "presets": {
            "text_providers": TEXT_PRESETS,
            "qwen_voices": QWEN_VOICES,
            "edge_voices": EDGE_VOICES,
            "openai_voices": OPENAI_VOICES,
            "default_preview_text": DEFAULT_PREVIEW_TEXT,
        },
        "tts_status": qwen_tts_status(cfg.tts.qwen_model_dir),
    }


@app.put("/api/settings")
def put_settings_api(body: SettingsUpdate):
    current = load_settings()
    text_in = dict(body.text_llm)
    if text_in.get("api_key") == "__CLEAR__":
        text_in["api_key"] = ""
    elif not (text_in.get("api_key") or "").strip():
        text_in["api_key"] = current.text_llm.api_key

    tts_in = dict(body.tts)
    if tts_in.get("openai_api_key") == "__CLEAR__":
        tts_in["openai_api_key"] = ""
    elif not (tts_in.get("openai_api_key") or "").strip():
        tts_in["openai_api_key"] = current.tts.openai_api_key

    updated = AppSettings.model_validate(
        {
            "brand_name": body.brand_name,
            "author_name": body.author_name,
            "default_aspect": body.default_aspect,
            "chromium_path": body.chromium_path or current.chromium_path,
            "text_llm": text_in,
            "image_api": body.image_api or current.image_api.model_dump(),
            "tts": tts_in,
        }
    )
    save_settings(updated)
    return {"settings": _public_settings(updated)}


@app.post("/api/settings/test")
def test_settings_api(body: TestLLMReq):
    cfg = load_settings()
    key = body.api_key.strip() or cfg.text_llm.api_key
    return test_text_llm(body.base_url, key, body.model, body.reasoning_effort)


@app.post("/api/settings/models")
def remote_models_api(body: ListModelsReq):
    cfg = load_settings()
    key = body.api_key.strip() or cfg.text_llm.api_key
    return {"models": list_remote_models(body.base_url, key)}


@app.get("/api/tts/status")
def tts_status_api():
    cfg = load_settings()
    return qwen_tts_status(cfg.tts.qwen_model_dir)


@app.post("/api/tts/unload")
def tts_unload_api():
    return unload_qwen_tts()


@app.post("/api/tts/preview")
def tts_preview_api(body: TTSPreviewReq):
    cfg = load_settings()
    mp3 = synthesize_preview(
        provider=body.provider,
        voice=body.voice,
        text=body.text,
        settings=cfg,
        speed=body.speed,
        edge_rate=body.edge_rate,
        language=body.language,
        device=body.device,
    )
    dur = round(probe_duration(mp3), 2)
    return {
        "audio_url": f"/previews/{mp3.name}?v={int(mp3.stat().st_mtime_ns)}",
        "duration": dur,
        "provider": body.provider,
        "voice": body.voice,
        "tts_status": qwen_tts_status(cfg.tts.qwen_model_dir),
    }


@app.put("/api/tts/voice")
def tts_quick_voice_api(body: QuickVoiceReq):
    cfg = load_settings()
    cfg.tts.provider = body.provider
    if body.provider == "local_qwen":
        cfg.tts.qwen_voice = body.voice
        if body.speed is not None:
            cfg.tts.qwen_speed = body.speed
    elif body.provider == "edge":
        cfg.tts.edge_voice = body.voice
        if body.edge_rate is not None:
            cfg.tts.edge_rate = body.edge_rate
    else:
        cfg.tts.openai_voice = body.voice
    save_settings(cfg)
    return {"settings": _public_settings(cfg), "tts_voice_label": _voice_label(body.provider, body.voice)}


@app.get("/api/series")
def series_index():
    return list_series()


@app.post("/api/series/plan", status_code=201)
def series_plan(body: PlanSeriesReq):
    return plan_custom_series(
        topic=body.topic,
        domain=body.domain,
        episode_count=body.episode_count,
        settings=load_settings(),
    )


@app.post("/api/series/{series_id}/episodes", status_code=201)
def episode_create(series_id: str, body: EpisodeCreateReq):
    if not get_series(series_id):
        raise HTTPException(404, "未找到该合集")
    ep = add_episode(
        series_id,
        ep_no=body.ep_no,
        title=body.title,
        core_concept=body.core_concept,
        intuition_analogy=body.intuition_analogy,
        key_formula=body.key_formula,
        prerequisites=body.prerequisites,
    )
    if not ep:
        raise HTTPException(409, f"该合集中已存在第 {body.ep_no} 集")
    return ep


@app.put("/api/episodes/{episode_id}")
def episode_edit(episode_id: int, body: EpisodeUpdateReq):
    updated = update_episode(
        episode_id,
        title=body.title,
        core_concept=body.core_concept,
        intuition_analogy=body.intuition_analogy,
        key_formula=body.key_formula,
        prerequisites=body.prerequisites,
    )
    if not updated:
        raise HTTPException(404, "未找到该集数")
    return updated


@app.delete("/api/episodes/{episode_id}")
def episode_remove(episode_id: int):
    if not delete_episode(episode_id):
        raise HTTPException(404, "未找到该集数")
    return {"deleted": episode_id}


@app.delete("/api/series/{series_id}")
def series_remove(series_id: str):
    if not delete_series(series_id):
        raise HTTPException(404, "未找到该合集")
    return {"deleted": series_id}


def _execute_bg_job(job: JobState, req: RunReq):
    def report(stage: str, msg: str):
        job.stage = stage
        job.logs.append(f"{datetime.now(TZ):%H:%M:%S}  {msg}")

    try:
        rec = run_episode_pipeline(
            episode_id=req.episode_id,
            custom_title=req.custom_title,
            domain=req.domain,
            extra_note=req.extra_note,
            aspect=req.aspect,
            make_cards=req.make_cards,
            make_video=req.make_video,
            mock=req.mock,
            report=report,
        )
        job.project_id = rec["id"]
        job.status = "success"
    except Exception as exc:  # noqa: BLE001
        job.error = str(exc)
        report(job.stage, f"任务失败：{exc}")
        job.status = "failed"


@app.post("/api/run", status_code=202)
def start_run(req: RunReq, tasks: BackgroundTasks):
    global active_job
    if active_job and active_job.status == "running":
        raise HTTPException(409, "已有制作任务正在运行中，请稍候完成后再启动新任务。")
    active_job = JobState(id=uuid4().hex)
    tasks.add_task(_execute_bg_job, active_job, req)
    return active_job


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id == "latest":
        return active_job
    if not active_job or active_job.id != job_id:
        raise HTTPException(404, "任务记录不存在或服务已重启")
    return active_job


def _enrich_project(record: dict) -> dict:
    pid = record["id"]
    out_dir = OUTPUTS_ROOT / pid
    cards_dir = out_dir / "cards"
    cards = []
    if cards_dir.is_dir():
        for png in sorted(cards_dir.glob("*.png")):
            cards.append(f"/outputs/{pid}/cards/{png.name}?v={int(png.stat().st_mtime_ns)}")
    video_file = out_dir / "video.mp4"
    video_url = (
        f"/outputs/{pid}/video.mp4?v={int(video_file.stat().st_mtime_ns)}"
        if video_file.is_file()
        else ""
    )
    zip_file = out_dir / "publish.zip"
    zip_url = (
        f"/outputs/{pid}/publish.zip?v={int(zip_file.stat().st_mtime_ns)}"
        if zip_file.is_file()
        else ""
    )
    return {
        **record,
        "has_cards": bool(cards),
        "has_video": bool(video_url),
        "mock": bool(record.get("mock")),
        "cards": cards,
        "video_url": video_url,
        "zip_url": zip_url,
    }


@app.get("/api/projects")
def projects_index():
    return [_enrich_project(p) for p in list_projects()]


@app.get("/api/projects/{project_id}")
def project_detail(project_id: str):
    out_dir = OUTPUTS_ROOT / project_id
    proj_file = out_dir / "project.json"
    if not proj_file.is_file():
        raise HTTPException(404, "未找到该作品档案")
    bp = EpisodeBlueprint.model_validate(json.loads(proj_file.read_text(encoding="utf-8")))
    records = [p for p in list_projects() if p["id"] == project_id]
    meta = (
        _enrich_project(records[0])
        if records
        else {"id": project_id, "aspect": "16:9", "cards": [], "video_url": "", "zip_url": ""}
    )
    return {
        "meta": meta,
        "blueprint": bp.model_dump(),
        "article_md": render_article_markdown(bp),
        "wechat_html": render_wechat_html(bp),
    }


@app.put("/api/projects/{project_id}")
def project_rerender(project_id: str, body: RerenderReq):
    rec = rerender_episode_project(
        project_id,
        body.blueprint,
        aspect=body.aspect,
        rebuild_cards=body.rebuild_cards,
        rebuild_video=body.rebuild_video,
    )
    return project_detail(rec["id"])


@app.delete("/api/projects/{project_id}")
def project_delete(project_id: str):
    out_dir = (OUTPUTS_ROOT / project_id).resolve()
    if out_dir.parent == OUTPUTS_ROOT.resolve() and out_dir.is_dir():
        shutil.rmtree(out_dir, ignore_errors=True)
    delete_project_record(project_id)
    return {"deleted": project_id}


OUTPUTS_ROOT.mkdir(parents=True, exist_ok=True)
PREVIEW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_ROOT), check_dir=False), name="outputs")
app.mount("/previews", StaticFiles(directory=str(PREVIEW_CACHE_DIR), check_dir=False), name="previews")

if Path("frontend/dist/index.html").is_file():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="spa")
else:

    @app.get("/")
    def unbuilt():
        return {"message": "前端尚未构建，请在 frontend 执行 npm run build", "docs": "/api/docs"}
