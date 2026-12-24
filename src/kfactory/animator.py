"""双引擎渲染器：
1. 3Blue1Brown / Manim 风格真实逐帧代码动画引擎（Playwright image2pipe -> FFmpeg MP4 + 烧录字幕）；
2. Jay Alammar 极简科技图解系列卡片渲染器（1080x1440 3:4 PNG）。
"""

import json
import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup, escape
from playwright.sync_api import sync_playwright

from .models import EpisodeBlueprint, VideoAspect
from .settings import AppSettings


def _mathfmt(text: str) -> Markup:
    """将公式里的 G_t、r_{t+1}、γ^{2} 渲染为规范 HTML 上下标（先转义防注入）。"""
    if not text:
        return Markup("")
    s = str(escape(text))
    s = re.sub(r"_\{([^}]+)\}", r"<sub>\1</sub>", s)
    s = re.sub(r"\^\{([^}]+)\}", r"<sup>\1</sup>", s)
    s = re.sub(r"_([A-Za-z0-9']+)", r"<sub>\1</sub>", s)
    s = re.sub(r"\^([A-Za-z0-9+\-']+)", r"<sup>\1</sup>", s)
    return Markup(s)


env = Environment(
    loader=PackageLoader("kfactory", "templates"),
    autoescape=True,
    undefined=StrictUndefined,
)
env.filters["mathfmt"] = _mathfmt


@contextmanager
def _browser_page(width: int, height: int, chromium_path: str):
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium_path or None)
        page = browser.new_page(viewport={"width": width, "height": height}, locale="zh-CN")
        try:
            yield page
        finally:
            browser.close()


def _escape_sub_path(path: Path) -> str:
    s = str(path.resolve())
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def render_tech_cards(
    blueprint: EpisodeBlueprint,
    out_dir: Path,
    settings: AppSettings,
    *,
    report=None,
) -> list[Path]:
    """渲染 Jay Alammar 风格 1080x1440 (3:4) 高清科技图解卡片。"""
    template = env.get_template("tech_card.html")
    cards_dir = out_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    total = len(blueprint.scenes)

    with _browser_page(1080, 1440, settings.chromium_path) as page:
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        for scene in blueprint.scenes:
            if report:
                report("cards", f"正在渲染第 {scene.step_no}/{total} 张科技图解卡片（{scene.visual_type}）…")
            page_errors.clear()
            html = template.render(
                blueprint=blueprint,
                scene=scene,
                scene_json=json.dumps(scene.model_dump(), ensure_ascii=False),
                total_scenes=total,
                brand=settings.brand_name,
                author=settings.author_name,
            )
            page.goto("about:blank")
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            if page_errors:
                raise RuntimeError(f"第 {scene.step_no} 张卡片脚本渲染异常：{page_errors[0]}")
            dest = cards_dir / f"{scene.step_no:02d}.png"
            page.screenshot(path=dest, type="png")
            paths.append(dest)
    return paths


def render_animated_video(
    blueprint: EpisodeBlueprint,
    segments: list[dict],
    srt_path: Path,
    out_dir: Path,
    settings: AppSettings,
    *,
    aspect: VideoAspect = "16:9",
    fps: int = 15,
    report=None,
) -> Path:
    """用 Playwright 确定性驱动 window.renderAt(t) 逐帧动画，直接内存管道送入 FFmpeg 合成 MP4。"""
    width, height = (1280, 720) if aspect == "16:9" else (720, 1280)
    template = env.get_template("video_scene.html")
    tmp_dir = out_dir / "_clips"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    clip_paths: list[Path] = []
    total = len(blueprint.scenes)
    seg_by_step = {s["step_no"]: s for s in segments}

    with _browser_page(width, height, settings.chromium_path) as page:
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        for scene in blueprint.scenes:
            seg = seg_by_step[scene.step_no]
            dur = float(seg["duration"])
            audio = Path(seg["audio_file"])
            clip = tmp_dir / f"clip_{scene.step_no:02d}.mp4"
            if report:
                report("video", f"正在渲染第 {scene.step_no}/{total} 幕算法动态动画（{scene.visual_type} · {dur:.1f}s）…")

            page_errors.clear()
            html = template.render(
                blueprint=blueprint,
                scene=scene,
                scene_json=json.dumps(scene.model_dump(), ensure_ascii=False),
                total_scenes=total,
                aspect=aspect,
                width=width,
                height=height,
                brand=settings.brand_name,
            )
            page.goto("about:blank")
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            if page_errors:
                raise RuntimeError(f"第 {scene.step_no} 幕动画脚本初始化异常：{page_errors[0]}")

            total_frames = max(12, int(round(dur * fps)))
            fade_out = max(0.0, dur - 0.25)
            vf_chain = (
                f"fps=30,fade=t=out:st={fade_out:.2f}:d=0.25"
                if scene.step_no == 1
                else f"fps=30,fade=t=in:st=0:d=0.20,fade=t=out:st={fade_out:.2f}:d=0.25"
            )
            cmd = [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "image2pipe",
                "-vcodec",
                "mjpeg",
                "-r",
                str(fps),
                "-i",
                "-",
                "-i",
                str(audio),
                "-vf",
                vf_chain,
                "-af",
                f"apad=whole_dur={dur:.3f}",
                "-t",
                f"{dur:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "44100",
                str(clip),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            assert proc.stdin is not None
            try:
                for i in range(total_frames):
                    progress = i / max(1, total_frames - 1)
                    page.evaluate("t => window.renderAt(t)", progress)
                    jpeg = page.screenshot(type="jpeg", quality=92)
                    proc.stdin.write(jpeg)
            finally:
                proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"第 {scene.step_no} 幕动画编码失败")
            if page_errors:
                raise RuntimeError(f"第 {scene.step_no} 幕逐帧动画异常：{page_errors[0]}")
            clip_paths.append(clip)

    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in clip_paths), encoding="utf-8")

    if report:
        report("video", "正在无缝拼接全集动画并烧录同步中文字幕…")

    dest_mp4 = out_dir / "video.mp4"
    font_size = 18 if aspect == "16:9" else 15
    margin_v = 18 if aspect == "16:9" else 22
    sub_style = (
        f"FontName=Noto Sans CJK SC,"
        f"FontSize={font_size},"
        f"Bold=1,"
        f"PrimaryColour=&H00F8FAFC,"
        f"OutlineColour=&H00070C18,"
        f"BackColour=&HB0070C18,"
        f"BorderStyle=4,"
        f"Outline=1,"
        f"Shadow=0,"
        f"Alignment=2,"
        f"MarginV={margin_v}"
    )
    sub_filter = f"subtitles='{_escape_sub_path(srt_path)}':force_style='{sub_style}'"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-vf",
            sub_filter,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(dest_mp4),
        ],
        check=True,
    )

    for p in clip_paths:
        p.unlink(missing_ok=True)
    concat_list.unlink(missing_ok=True)
    try:
        tmp_dir.rmdir()
    except OSError:
        pass
    return dest_mp4
