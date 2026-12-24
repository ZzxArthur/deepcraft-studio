"""AI 硬核知识合集一源双出主控流水线：分集蓝图 -> 科技图解卡片 -> 配音 -> 逐帧算法动画 MP4 -> 打包。"""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .animator import render_animated_video, render_tech_cards
from .generator import generate_episode_blueprint, mock_episode_blueprint
from .models import EpisodeBlueprint, SeriesDomain, VideoAspect
from .publisher import build_publish_bundle
from .settings import AppSettings, load_settings
from .storage import (
    DB_PATH,
    TZ,
    get_episode_context,
    mark_episode_done,
    upsert_project,
)
from .tts import synthesize_narration

OUTPUTS_ROOT = Path("outputs")


def run_episode_pipeline(
    *,
    episode_id: int | None = None,
    custom_title: str = "",
    domain: SeriesDomain = "强化学习",
    extra_note: str = "",
    aspect: VideoAspect | None = None,
    make_cards: bool = True,
    make_video: bool = True,
    mock: bool = False,
    settings: AppSettings | None = None,
    outputs_root: Path = OUTPUTS_ROOT,
    db_path: Path = DB_PATH,
    report: Callable[[str, str], None] | None = None,
) -> dict:
    cfg = (settings or load_settings()).model_copy(deep=True)
    chosen_aspect: VideoAspect = aspect or cfg.default_aspect

    def log(stage: str, msg: str):
        if report:
            report(stage, msg)

    series_id = "standalone"
    series_title = f"{domain}专题拆解"
    target_audience = "理工科学生、程序员与 AI 学习者"
    terminology: dict = {}
    ep_no = 1
    total_eps = 1
    title = custom_title.strip()
    core_concept = title[:24]
    intuition_analogy = ""
    key_formula = ""
    prev_title = ""
    next_title = ""

    if episode_id is not None:
        ctx = get_episode_context(episode_id, db_path=db_path)
        if not ctx:
            raise ValueError(f"未找到合集分集 #{episode_id}")
        ser = ctx["series"]
        ep = ctx["episode"]
        series_id = ser["id"]
        series_title = ser["title"]
        domain = ser["domain"]
        target_audience = ser["target_audience"]
        terminology = ser["terminology"]
        ep_no = ep["ep_no"]
        total_eps = ctx["total_eps"]
        title = title or ep["title"]
        core_concept = ep["core_concept"] or title[:24]
        intuition_analogy = ep["intuition_analogy"]
        key_formula = ep["key_formula"]
        prev_title = ctx["prev_episode"]["title"] if ctx["prev_episode"] else ""
        next_title = ctx["next_episode"]["title"] if ctx["next_episode"] else ""
        log("prepare", f"准备制作《{series_title}》EP{ep_no:02d}/{total_eps:02d}：《{title}》")
    elif not title:
        raise ValueError("请从合集大纲选定一集，或输入单集技术主题")
    else:
        log("prepare", f"准备制作自定义硬核专题：《{title}》（{domain}）")

    if mock:
        log("script", "正在生成离线硬核演示蓝图（7 幕算法分镜）…")
        bp = mock_episode_blueprint(
            series_title=series_title,
            domain=domain,
            ep_no=ep_no,
            total_eps=total_eps,
            title=title,
            core_concept=core_concept,
            intuition_analogy=intuition_analogy or "用直观日常系统类比底层算法机制",
            key_formula=key_formula or "Q(s,a) ← Q + α[r + γ·max Q(s',a') − Q]",
            prev_title=prev_title,
            next_title=next_title,
        )
    else:
        log("script", f"正在用 {cfg.text_llm.model} 编排 3Blue1Brown 动画分镜与彩色公式拆解…")
        bp = generate_episode_blueprint(
            series_title=series_title,
            domain=domain,
            target_audience=target_audience,
            terminology=terminology,
            ep_no=ep_no,
            total_eps=total_eps,
            title=title,
            core_concept=core_concept,
            intuition_analogy=intuition_analogy,
            key_formula=key_formula,
            prev_title=prev_title,
            next_title=next_title,
            extra_note=extra_note,
            settings=cfg,
        )

    project_id = f"ep{ep_no:02d}-{datetime.now(TZ):%Y%m%d-%H%M%S}-{uuid4().hex[:5]}"
    out_dir = outputs_root / project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "project.json").write_text(bp.model_dump_json(indent=2), encoding="utf-8")

    card_files: list[Path] = []
    if make_cards:
        card_files = render_tech_cards(bp, out_dir, cfg, report=log)

    video_duration = 0.0
    has_video = False
    if make_video:
        max_sub = 24 if chosen_aspect == "16:9" else 16
        segments, srt_path, video_duration = synthesize_narration(
            bp, out_dir, cfg, max_sub_chars=max_sub, report=log
        )
        (out_dir / "audio" / "segments.json").write_text(
            json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        render_animated_video(
            bp,
            segments,
            srt_path,
            out_dir,
            cfg,
            aspect=chosen_aspect,
            report=log,
        )
        has_video = (out_dir / "video.mp4").is_file()

    log("package", "正在生成公众号科技专栏富文本与全套发布压缩包…")
    build_publish_bundle(bp, out_dir)

    if episode_id is not None:
        mark_episode_done(episode_id, project_id, db_path=db_path)

    record = upsert_project(
        project_id,
        series_id=series_id,
        series_title=bp.series_title,
        episode_id=episode_id,
        ep_no=bp.ep_no,
        total_eps=bp.total_eps,
        title=bp.title,
        core_concept=bp.core_concept,
        domain=bp.domain,
        intuition_analogy=bp.intuition_analogy,
        aspect=chosen_aspect,
        card_count=len(card_files),
        has_cards=bool(card_files),
        has_video=has_video,
        video_duration=video_duration,
        mock=mock,
        db_path=db_path,
    )
    log(
        "done",
        f"制作完成！产出 {len(card_files)} 张科技图解卡"
        + (f" + {video_duration:.1f}s ({chosen_aspect}) 算法动画视频" if has_video else ""),
    )
    return record


def rerender_episode_project(
    project_id: str,
    blueprint: EpisodeBlueprint,
    *,
    aspect: VideoAspect = "16:9",
    rebuild_cards: bool = True,
    rebuild_video: bool = False,
    settings: AppSettings | None = None,
    outputs_root: Path = OUTPUTS_ROOT,
    db_path: Path = DB_PATH,
    report: Callable[[str, str], None] | None = None,
) -> dict:
    cfg = (settings or load_settings()).model_copy(deep=True)
    out_dir = outputs_root / project_id
    if not out_dir.is_dir():
        raise ValueError("作品目录不存在")

    (out_dir / "project.json").write_text(blueprint.model_dump_json(indent=2), encoding="utf-8")

    card_files = list((out_dir / "cards").glob("*.png")) if (out_dir / "cards").is_dir() else []
    if rebuild_cards:
        card_files = render_tech_cards(blueprint, out_dir, cfg, report=report)

    video_path = out_dir / "video.mp4"
    video_duration = 0.0
    if rebuild_video:
        max_sub = 24 if aspect == "16:9" else 16
        segments, srt_path, video_duration = synthesize_narration(
            blueprint, out_dir, cfg, max_sub_chars=max_sub, report=report
        )
        (out_dir / "audio" / "segments.json").write_text(
            json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        render_animated_video(blueprint, segments, srt_path, out_dir, cfg, aspect=aspect, report=report)
    elif (out_dir / "audio" / "segments.json").is_file():
        segs = json.loads((out_dir / "audio" / "segments.json").read_text(encoding="utf-8"))
        video_duration = round(sum(float(s.get("duration", 0)) for s in segs), 2)

    build_publish_bundle(blueprint, out_dir)
    return upsert_project(
        project_id,
        series_id="",
        series_title=blueprint.series_title,
        episode_id=None,
        ep_no=blueprint.ep_no,
        total_eps=blueprint.total_eps,
        title=blueprint.title,
        core_concept=blueprint.core_concept,
        domain=blueprint.domain,
        intuition_analogy=blueprint.intuition_analogy,
        aspect=aspect,
        card_count=len(card_files),
        has_cards=bool(card_files),
        has_video=video_path.is_file(),
        video_duration=video_duration,
        mock=False,
        db_path=db_path,
    )
