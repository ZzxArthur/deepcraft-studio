"""3Blue1Brown × Jay Alammar 风格的硬核 AI 课程单集拆解与动画分镜生成器。"""

import json
from typing import get_args, get_origin

from openai import OpenAI
from pydantic import BaseModel

from .models import (
    ArticleSection,
    DeepArticle,
    EpisodeBlueprint,
    EpisodeScene,
    FormulaTerm,
    SeriesDomain,
    SocialCopy,
)
from .settings import AppSettings

SYSTEM_PROMPT = """你是顶级 AI 硬核科普导演与技术专栏作者（兼具 3Blue1Brown 的数学直觉可视化功力与 Jay Alammar 的清晰架构图解能力）。
你的受众是理工科学生、程序员与想真正看懂底层原理的 AI 学习者。请根据给定的连载合集上下文，严格按 JSON Schema 生成本集「一源双出」蓝图（同时驱动 3Blue1Brown 极客动画视频 + Jay Alammar 科技图解系列卡片与深度长文）。

硬性要求：
1. 讲解深度原则：「绝妙生活直觉类比开局 + 保留 1~2 个最核心的数学公式/张量维度并逐项彩色拆解」。拒绝鸡汤、拒绝浮夸营销腔、拒绝 AI 套话（严禁「不仅如此」「总而言之」「引人深思」「在这个日新月异的时代」）。
2. 连载合集感：有上一集时在 recap_prev 简短回顾衔接；有下一集时在 next_teaser 埋下自然追更钩子；术语严格遵守合集术语表。
3. 必须产出恰好 7 幕（scenes，step_no 1~7），每幕必须选配最契合的真实代码可视化类型（visual_type）并填好对应的 visual_data，绝不堆砌纯文字墙：
   - 第1幕 (role="intro", visual_type="title_card"): 开场悬念 + 上集回顾，visual_data 填 {"highlights":["核心关键词1","核心关键词2","核心关键词3"]}。
   - 第2幕 (role="intuition", visual_type 选 "arch_flow" 或 "gridworld_rl"): 用绝妙生活类比讲清核心直觉。
   - 第3幕 (role="architecture", visual_type 选 "arch_flow" / "neural_flow" / "attention_matrix"): 拆解核心模块与数据流。
   - 第4幕 (role="formula", visual_type="formula_breakdown"): **核心公式彩色逐项拆解**！必须填清晰的 formula_expr（Unicode 数学符号如 Q(s,a) ← Q + α[r + γ·max Q(s',a') − Q]），并在 formula_terms 填 3~5 个彩色符号拆解（symbol、color 轮换 blue/amber/emerald/rose/purple、meaning 用一句大白话讲透该符号的物理/直觉含义）。
   - 第5幕 (role="simulation", visual_type 按领域选真实演进动画：强化学习优先 "gridworld_rl"，深度学习/优化优先 "loss_curve" 或 "neural_flow"，Transformer/大模型优先 "attention_matrix"): 演示算法一步步收敛或权重动态变化的过程！
   - 第6幕 (role="pitfall", visual_type 选 "loss_curve" 或 "arch_flow"): 工程最容易踩的 1 个关键坑或核心超参直觉（例如学习率/折扣因子γ/缩放因子√d_k 的作用）。
   - 第7幕 (role="summary", visual_type="arch_flow"): 3 点硬核复盘 + 下集预告。
4. 各 visual_type 的 visual_data 结构规范：
   - "arch_flow": {"nodes":[{"title":"模块名≤10字","sub":"维度或作用≤16字","tag":"步骤/角色"}],"edges":["连线标注1","连线标注2"],"note":"底部类比或维度注释≤32字"}（nodes 填 3~4 个）
   - "gridworld_rl": {"goal_label":"终点+10","trap_label":"陷阱-10","legend":"智能体从随机试错到收敛最优路径"}
   - "neural_flow": {"layers":["输入层","隐藏层1","隐藏层2","输出概率"],"inputs":["x1","x2","x3"],"outputs":["动作A","动作B","动作C"],"mode":"forward"或"backprop"}
   - "attention_matrix": {"tokens":["猫","追","老鼠","因为","它","很饿"],"focus_index":4,"note":"“它”把最高注意力权重分配给“猫”"}（tokens 填 5~6 个中文短词）
   - "loss_curve": {"x_label":"训练步数 / 参数 θ","y_label":"损失 Loss / 回报","mode":"descent"或"reward","annotations":["初始高误差","快速下降区","收敛最优解"]}
   - "formula_breakdown": {"context":"公式直观应用场景≤28字"}
   - "title_card": {"highlights":["关键词1","关键词2","关键词3"]}
5. 每幕 narration 控制在 **35~65 字**，沉稳、清晰、像优秀技术博主（如 3Blue1Brown 中文版）在娓娓道来，7 幕合起来约 320~420 字（约 65~90 秒紧凑成片）。
6. takeaway 是图解底部的核心结论（≤55 字，精炼有力）。
7. 同步产出 social（B站视频标题与简介、小红书 3~4 个硬核吸睛标题、笔记正文、#话题、置顶互动评论）和 article（公众号/知乎深度技术长文，含导语、3~4 个清晰递进章节约 1000~1500 字、结尾下集预告）。

请严格只返回一个符合下方 JSON Schema 的 JSON 对象：
"""


def _prune_extra(value, annotation):
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if not isinstance(value, dict):
            return value
        return {
            key: _prune_extra(val, annotation.model_fields[key].annotation)
            for key, val in value.items()
            if key in annotation.model_fields
        }
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is list and isinstance(value, list) and args:
        return [_prune_extra(item, args[0]) for item in value]
    if args and isinstance(value, dict):
        for candidate in args:
            if isinstance(candidate, type) and issubclass(candidate, BaseModel):
                return _prune_extra(value, candidate)
    return value


def _extract_json(raw_text: str) -> dict:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def generate_episode_blueprint(
    *,
    series_title: str,
    domain: SeriesDomain,
    target_audience: str,
    terminology: dict,
    ep_no: int,
    total_eps: int,
    title: str,
    core_concept: str,
    intuition_analogy: str,
    key_formula: str,
    prev_title: str = "",
    next_title: str = "",
    extra_note: str = "",
    settings: AppSettings,
) -> EpisodeBlueprint:
    cfg = settings.text_llm
    if not cfg.api_key.strip():
        raise RuntimeError("请先在「模型与 API 配置」页面填写文本模型 API Key，或先勾选离线演示模式。")

    schema = EpisodeBlueprint.model_json_schema()
    user_payload = {
        "合集名称": series_title,
        "领域": domain,
        "目标受众": target_audience,
        "统一术语表": terminology,
        "当前集数": f"EP{ep_no:02d} / 共 {total_eps} 讲",
        "本集标题": title,
        "核心概念": core_concept,
        "参考直觉类比": intuition_analogy,
        "参考核心公式": key_formula,
        "上一集标题": prev_title or "无（本集是合集第 1 讲）",
        "下一集标题": next_title or "无（本集是合集收官篇）",
        "创作者补充要求": extra_note.strip()[:240],
    }

    options: dict = {"max_tokens": cfg.max_tokens}
    if cfg.json_mode:
        options["response_format"] = {"type": "json_object"}
    if cfg.reasoning_effort:
        options["reasoning_effort"] = cfg.reasoning_effort

    with OpenAI(
        api_key=cfg.api_key.strip(),
        base_url=cfg.base_url.strip() or "https://api.openai.com/v1",
        timeout=150,
        max_retries=1,
    ) as client:
        res = client.chat.completions.create(
            model=cfg.model.strip(),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT + json.dumps(schema, ensure_ascii=False)},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            **options,
        )

    if not res.choices or not res.choices[0].message.content:
        raise ValueError("模型未返回有效文本内容（请在设置页确认 max_tokens 足够容纳推理与 JSON 输出）。")

    raw = _extract_json(res.choices[0].message.content)
    cleaned = _prune_extra(raw, EpisodeBlueprint)
    bp = EpisodeBlueprint.model_validate(cleaned)
    bp.series_title = series_title
    bp.ep_no = ep_no
    bp.total_eps = total_eps
    return bp


def mock_episode_blueprint(
    *,
    series_title: str = "从零讲透强化学习（15 讲）",
    domain: SeriesDomain = "强化学习",
    ep_no: int = 1,
    total_eps: int = 15,
    title: str = "什么是强化学习？用走迷宫讲透试错与奖励反馈",
    core_concept: str = "Agent-Environment 闭环",
    intuition_analogy: str = "教小狗接飞盘或蒙眼走迷宫：没人给标准答案，只有每一步给糖还是扣分",
    key_formula: str = "G_t = r_{t+1} + γ·r_{t+2} + γ²·r_{t+3} + …",
    prev_title: str = "",
    next_title: str = "马尔可夫决策过程 MDP：把现实世界压缩成 5 个符号",
) -> EpisodeBlueprint:
    """高还原离线硬核演示蓝图，用于零成本验证 3Blue1Brown 动画与 Jay Alammar 科技图解链路。"""
    sim_type = "attention_matrix" if domain == "深度学习" else "gridworld_rl"
    scenes = [
        EpisodeScene(
            step_no=1,
            role="intro",
            visual_type="title_card",
            heading=title[:32],
            subtitle_badge=f"EP{ep_no:02d} / {total_eps:02d}",
            takeaway=f"合集《{series_title}》第 {ep_no} 讲：用直观可视化与核心公式拆透 {core_concept}。",
            visual_data={"highlights": [core_concept, "生活直觉类比", "核心公式逐项拆解"]},
            narration=f"欢迎来到《{series_title}》第 {ep_no} 集。今天我们不背枯燥定义，用不到两分钟，把「{core_concept}」的底层直觉和核心公式彻底讲透。",
        ),
        EpisodeScene(
            step_no=2,
            role="intuition",
            visual_type="arch_flow",
            heading="先看直觉：没有老师，怎么学会最优策略？",
            subtitle_badge="直觉类比",
            takeaway=intuition_analogy[:55],
            visual_data={
                "nodes": [
                    {"title": "Agent 智能体", "sub": "观察状态并选动作 a", "tag": "决策者"},
                    {"title": "Environment 环境", "sub": "返回新状态 s' 与奖惩 r", "tag": "裁判"},
                    {"title": "Policy 策略 π", "sub": "根据回报迭代修正偏好", "tag": "大脑"},
                ],
                "edges": ["输出动作 a_t", "反馈 s_{t+1}, r_{t+1}"],
                "note": f"核心直觉：{intuition_analogy[:30]}",
            },
            narration=f"监督学习像有老师批改标准答案；但强化学习完全不同，它就像{intuition_analogy}，智能体只能靠不断和环境交互试错来摸索规律。",
        ),
        EpisodeScene(
            step_no=3,
            role="architecture",
            visual_type="neural_flow" if domain != "强化学习" else "arch_flow",
            heading="把交互闭环拆成 4 个可计算的量",
            subtitle_badge="核心架构",
            takeaway="无论围棋、自动驾驶还是大模型对齐，底层都能抽象成同一套状态-动作-奖励闭环。",
            visual_data={
                "nodes": [
                    {"title": "状态 State (s)", "sub": "当前局面的完整观测", "tag": "输入"},
                    {"title": "动作 Action (a)", "sub": "此刻允许做的选择", "tag": "输出"},
                    {"title": "奖励 Reward (r)", "sub": "环境给出的即时标量分", "tag": "信号"},
                    {"title": "长期回报 Return (G)", "sub": "面向未来的折扣总分", "tag": "目标"},
                ],
                "edges": ["映射", "触发", "累加"],
                "note": "所有强化学习算法的唯一目标：最大化期望长期回报 E[G_t]",
            },
            narration="要把这个过程写进代码，我们只需要盯紧四个核心变量：当前所处的状态 s、做出的动作 a、环境给的即时奖励 r，以及最终追求的长期总回报 G。",
        ),
        EpisodeScene(
            step_no=4,
            role="formula",
            visual_type="formula_breakdown",
            heading="核心公式拆解：如何平衡眼前与未来？",
            subtitle_badge="公式直觉",
            takeaway="折扣因子 γ 决定了智能体是只顾眼前的短视鬼，还是谋划十步的战略家。",
            formula_expr=key_formula or "G_t = r_{t+1} + γ·r_{t+2} + γ²·r_{t+3} + …",
            formula_terms=[
                FormulaTerm(symbol="G_t", color="blue", meaning="从 t 时刻出发能拿到的长期总回报"),
                FormulaTerm(symbol="r_{t+1}", color="amber", meaning="走完眼前这一步立刻拿到的即时奖惩"),
                FormulaTerm(symbol="γ ∈ [0,1)", color="emerald", meaning="远见折扣系数：越接近 1 越看重长远收益"),
                FormulaTerm(symbol="γ²·r_{t+3}", color="purple", meaning="越遥远的奖励权重衰减，防止无穷发散"),
            ],
            visual_data={"context": "折扣回报方程：用 1 个参数 γ 量化“远见”"},
            narration="来看本集最核心的折扣回报公式。G_t 是长期总分，r 是眼前这一步的得分，而绿色的 γ 是远见系数：γ 越接近 1，智能体就越懂得为了终点大奖忍耐眼前的苦。",
        ),
        EpisodeScene(
            step_no=5,
            role="simulation",
            visual_type=sim_type,
            heading="动态演进：看智能体如何从乱撞到收敛",
            subtitle_badge="算法推演",
            takeaway="每一次踩坑扣分，都会沿轨迹把危险估值反向传回起点，最终涌现出全局最优路径。",
            visual_data={
                "goal_label": "终点 +10",
                "trap_label": "陷阱 -10",
                "legend": "Episode 1 随机撞坑 → Episode 20 价值热力图反向扩散并锁定最优策略",
                "tokens": ["猫", "追", "老鼠", "因为", "它", "很饿"],
                "focus_index": 4,
            },
            narration="看画面中的网格世界推演：第一轮智能体完全蒙眼乱撞踩进红坑；随着轮次增加，终点的正奖励像热力波一样一格格反向传回起点，最终走出了完美避坑的最短路径。",
        ),
        EpisodeScene(
            step_no=6,
            role="pitfall",
            visual_type="loss_curve",
            heading="实战深坑：为什么奖励函数写歪，AI 会学会卡 Bug？",
            subtitle_badge="工程避坑",
            takeaway="奖励设计不当会触发 Reward Hacking：模型只优化高分指标，却背离了人类真实意图。",
            visual_data={
                "x_label": "训练回合 Episode",
                "y_label": "平均累计回报 Return",
                "mode": "reward",
                "annotations": ["初期剧烈探索震荡", "策略跃升拐点", "稳定收敛高原"],
            },
            narration="工程里最容易踩的坑叫奖励黑客：如果只给“捡金币”加分、不给终点设限，智能体可能学会原地兜圈刷金币根本不通关。所以奖励塑形必须对齐真实目标。",
        ),
        EpisodeScene(
            step_no=7,
            role="summary",
            visual_type="arch_flow",
            heading="本集硬核带走 & 下集预告",
            subtitle_badge="合集串联",
            takeaway=f"下一集我们将进入：{next_title or '进阶算法拆解'}，点合集追更不迷路。",
            visual_data={
                "nodes": [
                    {"title": "1. 闭环本质", "sub": "试错交互 + 延迟奖励反馈", "tag": "记住"},
                    {"title": "2. 远见杠杆", "sub": "折扣因子 γ 平衡短期与长期", "tag": "记住"},
                    {"title": "3. 下集预告", "sub": (next_title or "系列下一讲")[:16], "tag": f"EP{ep_no + 1:02d}"},
                ],
                "edges": ["衔接", "预告"],
                "note": f"《{series_title}》持续连载中",
            },
            narration=f"一句话总结：强化学习就是用折扣回报公式，让智能体在试错中把长期价值最大化。下一集我们拆解「{next_title or '下一核心模块'}」，记得收藏合集追更。",
        ),
    ]
    return EpisodeBlueprint(
        series_title=series_title,
        ep_no=ep_no,
        total_eps=total_eps,
        title=title,
        core_concept=core_concept,
        domain=domain,
        recap_prev=f"上集回顾：{prev_title}" if prev_title else "本集为合集开篇，零前置要求",
        next_teaser=f"下集预告（EP{ep_no + 1:02d}）：{next_title}" if next_title else "合集完结，感谢一路追更",
        intuition_analogy=intuition_analogy,
        key_formula=key_formula,
        scenes=scenes,
        social=SocialCopy(
            bilibili_title=f"【{series_title} EP{ep_no:02d}】{title} | 硬核动画图解",
            bilibili_desc=f"本集是《{series_title}》第 {ep_no}/{total_eps} 讲，聚焦核心概念 {core_concept}。\n00:00 痛点与直觉类比\n00:25 交互闭环与核心公式拆解\n00:50 动态演进与工程避坑\n下集预告：{next_title or '敬请期待'}",
            xhs_titles=[
                f"EP{ep_no:02d}｜一张图看懂{core_concept}，终于不再云里雾里！",
                f"{series_title}第{ep_no}讲：{core_concept}直觉与公式拆解",
                f"别再死背公式了！用走迷宫彻底讲透{core_concept}",
            ],
            xhs_body=(
                f"📚《{series_title}》持续更新至第 {ep_no}/{total_eps} 讲！\n\n"
                f"很多人学「{core_concept}」一上来就被符号劝退，其实底层直觉特别简单：{intuition_analogy}。\n\n"
                f"这组 7 张图按「直觉类比 → 架构闭环 → 彩色公式拆解 → 网格推演 → 实战避坑」一步步拆开，建议收藏进你的 AI 学习合集。\n\n"
                f"👉 下集预告：{next_title or '下一核心章节'}"
            ),
            hashtags=[f"#{domain}", f"#{core_concept.split()[0]}", "#AI学习合集", "#深度学习", "#人工智能"],
            pinned_comment=f"完整《{series_title}》合集已按 EP01→EP{total_eps:02d} 排好目录，点主页合集顺序看效果最好！这集公式哪一步还想看代码实现，评论区告诉我。",
        ),
        article=DeepArticle(
            title=f"【{series_title} · EP{ep_no:02d}】{title}",
            summary=f"用生活直觉 + 彩色公式拆解彻底讲透 {core_concept}，附动态推演与工程避坑指南。",
            lead=f"这是硬核连载合集《{series_title}》的第 {ep_no} 讲。本集我们只攻克一个核心地基：{core_concept}。",
            sections=[
                ArticleSection(
                    heading="一、脱离公式先看直觉：为什么需要它？",
                    body=f"在传统监督学习里，样本自带标准答案。但现实中的序列决策问题往往没有即时标准答案，就像{intuition_analogy}。系统必须通过与环境持续交互，从延迟的奖惩信号里反向提炼出最优策略。",
                ),
                ArticleSection(
                    heading="二、核心公式逐项拆解",
                    body=f"本集最关键的数学表达是：{key_formula}。\n\n拆开看其实毫无门槛：左侧代表长期累计目标，中间的即时奖励 r 决定每一步的直观反馈，而折扣系数 γ 则是算法里最精妙的“远见旋钮”——把短期贪婪和长期战略放进同一把尺子里权衡。",
                ),
                ArticleSection(
                    heading="三、动态收敛与工程实战避坑",
                    body="在真实网格世界与大模型训练中，算法会经历从盲目探索到价值反向传播、再到策略稳定收敛的三个阶段。工程落地时最需要警惕的是奖励黑客（Reward Hacking）与超参失衡导致的震荡。",
                ),
            ],
            closing_teaser=f"下集预告（EP{ep_no + 1:02d}）：{next_title or '系列进阶篇'}。欢迎留言你想在合集里优先拆解的论文或算法！",
        ),
    )
