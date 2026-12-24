"""公众号/知乎科技专栏富文本渲染与合集全套 ZIP 打包器。"""

import html as html_lib
from pathlib import Path
from zipfile import ZipFile

from .models import EpisodeBlueprint


def render_article_markdown(bp: EpisodeBlueprint) -> str:
    art = bp.article
    lines = [
        f"# {art.title}",
        "",
        f"> **合集**：《{bp.series_title}》 · EP{bp.ep_no:02d}/{bp.total_eps:02d}  ",
        f"> **核心概念**：{bp.core_concept}",
        "",
        art.lead,
        "",
    ]
    if bp.key_formula:
        lines.extend(["```text", f"核心公式：{bp.key_formula}", "```", ""])
    for sec in art.sections:
        lines.append(f"## {sec.heading}")
        lines.append("")
        lines.append(sec.body)
        lines.append("")
    lines.extend(["---", "", f"**下集预告**：{art.closing_teaser}"])
    return "\n".join(lines).strip() + "\n"


def render_wechat_html(bp: EpisodeBlueprint) -> str:
    """克制硬核的科技专栏内联 CSS 富文本（适配微信公众号 & 知乎直接粘贴）。"""
    art = bp.article
    parts = [
        '<section style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Microsoft YaHei\',sans-serif;'
        'color:#0f172a;line-height:1.85;font-size:16px;letter-spacing:0.03em;padding:6px 4px;">',
        f'<section style="background:#f1f5f9;border-left:4px solid #2563eb;padding:13px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;font-size:14px;color:#334155;">'
        f'<strong>连载合集：</strong>《{html_lib.escape(bp.series_title)}》 · 第 {bp.ep_no:02d}/{bp.total_eps:02d} 讲<br/>'
        f'<strong>直觉类比：</strong>{html_lib.escape(bp.intuition_analogy)}</section>',
        f'<p style="margin:0 0 18px;color:#1e293b;">{html_lib.escape(art.lead)}</p>',
    ]
    if bp.key_formula:
        parts.append(
            '<section style="background:#0b1121;color:#60a5fa;font-family:Menlo,Consolas,monospace;'
            'padding:14px 18px;border-radius:10px;margin:18px 0 22px;text-align:center;font-size:15px;font-weight:700;">'
            f'{html_lib.escape(bp.key_formula)}</section>'
        )
    for sec in art.sections:
        parts.append(
            f'<h2 style="font-size:18px;font-weight:800;color:#0f172a;margin:26px 0 12px;'
            f'padding-bottom:6px;border-bottom:2px solid #dbeafe;">{html_lib.escape(sec.heading)}</h2>'
        )
        for para in sec.body.splitlines():
            p = para.strip()
            if p:
                parts.append(f'<p style="margin:0 0 14px;text-align:justify;color:#1e293b;">{html_lib.escape(p)}</p>')
    parts.append(
        '<section style="margin-top:24px;padding:14px 16px;background:#ecfdf5;border:1px solid #a7f3d0;'
        'border-radius:10px;font-size:15px;color:#065f46;">'
        f'<strong>追更与下集预告：</strong>{html_lib.escape(art.closing_teaser)}</section>'
    )
    parts.append("</section>")
    return "\n".join(parts)


def build_publish_bundle(bp: EpisodeBlueprint, out_dir: Path) -> Path:
    (out_dir / "article.md").write_text(render_article_markdown(bp), encoding="utf-8")
    (out_dir / "article_wechat.html").write_text(render_wechat_html(bp), encoding="utf-8")
    social_txt = (
        f"【B站 / 视频号标题】\n{bp.social.bilibili_title}\n\n"
        f"【视频简介】\n{bp.social.bilibili_desc}\n\n"
        "【小红书备选标题】\n"
        + "\n".join(f"{i}. {t}" for i, t in enumerate(bp.social.xhs_titles, 1))
        + f"\n\n【小红书正文】\n{bp.social.xhs_body}\n\n"
        + " ".join(bp.social.hashtags)
        + f"\n\n【推荐置顶首评】\n{bp.social.pinned_comment}\n"
    )
    (out_dir / "social_copy.txt").write_text(social_txt, encoding="utf-8")

    zip_path = out_dir / "publish.zip"
    with ZipFile(zip_path, "w") as zf:
        for name in ("article.md", "article_wechat.html", "social_copy.txt"):
            p = out_dir / name
            if p.is_file():
                zf.write(p, name)
        cards_dir = out_dir / "cards"
        if cards_dir.is_dir():
            for png in sorted(cards_dir.glob("*.png")):
                zf.write(png, f"cards/{png.name}")
        video_file = out_dir / "video.mp4"
        if video_file.is_file():
            zf.write(video_file, "video.mp4")
        srt_file = out_dir / "audio" / "subtitles.srt"
        if srt_file.is_file():
            zf.write(srt_file, "subtitles.srt")
    return zip_path
