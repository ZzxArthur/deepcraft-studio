"""AI 硬核知识连载合集的数据契约：单集蓝图同时驱动 3Blue1Brown 动画视频与 Jay Alammar 科技图解长图文。"""

from typing import Any, Literal

from pydantic import BaseModel, Field

SeriesDomain = Literal["强化学习", "深度学习", "大模型与Agent", "AI前沿"]
VideoAspect = Literal["16:9", "9:16"]

SceneVisualType = Literal[
    "title_card",
    "gridworld_rl",
    "formula_breakdown",
    "neural_flow",
    "attention_matrix",
    "loss_curve",
    "arch_flow",
]

SceneRole = Literal[
    "intro",
    "intuition",
    "architecture",
    "formula",
    "simulation",
    "pitfall",
    "summary",
]


class FormulaTerm(BaseModel):
    symbol: str = Field(min_length=1, max_length=24)
    color: Literal["blue", "amber", "emerald", "rose", "purple"] = "blue"
    meaning: str = Field(min_length=2, max_length=48)


class EpisodeScene(BaseModel):
    step_no: int = Field(ge=1, le=12)
    role: SceneRole
    visual_type: SceneVisualType
    heading: str = Field(min_length=2, max_length=36)
    subtitle_badge: str = Field(default="", max_length=24)
    takeaway: str = Field(min_length=6, max_length=120)
    # 若该幕涉及核心公式，可填 formula_latex（易读纯文本/Unicode公式）与彩色逐项拆解 terms
    formula_expr: str = Field(default="", max_length=120)
    formula_terms: list[FormulaTerm] = Field(default_factory=list)
    # 供动画与静态科技图解共享的结构化可视化参数
    visual_data: dict[str, Any] = Field(default_factory=dict)
    # 沉稳硬核口播解说（每幕 35~85 字）
    narration: str = Field(min_length=12, max_length=220)


class SocialCopy(BaseModel):
    bilibili_title: str = Field(min_length=4, max_length=60)
    bilibili_desc: str = Field(min_length=20, max_length=600)
    xhs_titles: list[str] = Field(min_length=3, max_length=5)
    xhs_body: str = Field(min_length=40, max_length=1200)
    hashtags: list[str] = Field(min_length=3, max_length=8)
    pinned_comment: str = Field(min_length=8, max_length=240)


class ArticleSection(BaseModel):
    heading: str = Field(min_length=2, max_length=56)
    body: str = Field(min_length=40, max_length=2400)


class DeepArticle(BaseModel):
    title: str = Field(min_length=4, max_length=80)
    summary: str = Field(min_length=10, max_length=180)
    lead: str = Field(min_length=20, max_length=500)
    sections: list[ArticleSection] = Field(min_length=3, max_length=6)
    closing_teaser: str = Field(min_length=8, max_length=220)


class EpisodeBlueprint(BaseModel):
    series_title: str = Field(min_length=2, max_length=48)
    ep_no: int = Field(ge=1, le=99)
    total_eps: int = Field(ge=1, le=99)
    title: str = Field(min_length=4, max_length=44)
    core_concept: str = Field(min_length=2, max_length=40)
    domain: SeriesDomain
    recap_prev: str = Field(default="", max_length=140)
    next_teaser: str = Field(default="", max_length=140)
    intuition_analogy: str = Field(min_length=8, max_length=200)
    key_formula: str = Field(default="", max_length=120)
    scenes: list[EpisodeScene] = Field(min_length=6, max_length=9)
    social: SocialCopy
    article: DeepArticle


class PlannedEpisode(BaseModel):
    ep_no: int = Field(ge=1, le=60)
    title: str = Field(min_length=4, max_length=50)
    core_concept: str = Field(min_length=2, max_length=40)
    intuition_analogy: str = Field(min_length=6, max_length=160)
    key_formula: str = Field(default="", max_length=100)
    prerequisites: str = Field(default="", max_length=100)


class PlannedSeries(BaseModel):
    title: str = Field(min_length=4, max_length=48)
    domain: SeriesDomain
    tagline: str = Field(min_length=6, max_length=120)
    target_audience: str = Field(min_length=4, max_length=100)
    episodes: list[PlannedEpisode] = Field(min_length=3, max_length=30)
