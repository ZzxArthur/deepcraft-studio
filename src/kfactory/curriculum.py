"""内置 3 套硬核 AI 连载合集大纲（强化学习 / 深度学习 / 现代大模型与 Agent）与 AI 课程规划器。"""

import json
import re
from pathlib import Path
from uuid import uuid4

from openai import OpenAI

from .models import PlannedSeries, SeriesDomain
from .settings import AppSettings
from .storage import DB_PATH, add_episode, upsert_series

BUILTIN_SERIES: list[dict] = [
    {
        "id": "rl-zero-to-hero",
        "title": "从零讲透强化学习（15 讲）",
        "domain": "强化学习",
        "tagline": "从走迷宫 MDP 到 PPO、RLHF 与 DeepSeek-R1 的 GRPO，一套合集把 RL 底层直觉与公式彻底打通。",
        "target_audience": "理工科学生、程序员与想真正看懂 RL 的 AI 学习者",
        "terminology": {
            "Agent": "智能体（做决策的主角）",
            "Environment": "环境（给反馈的世界）",
            "Policy π": "策略（在状态 s 下选动作 a 的概率分布）",
            "Reward r": "即时奖励",
            "Return G": "长期折扣累计回报",
        },
        "episodes": [
            (1, "什么是强化学习？用走迷宫讲透试错与奖励反馈", "Agent-Environment 闭环", "教小狗接飞盘或蒙眼走迷宫：没人告诉你标准答案，只有每一步给糖还是扣分", "G_t = r_{t+1} + γ·r_{t+2} + γ²·r_{t+3} + …", "无（合集开篇）"),
            (2, "马尔可夫决策过程 MDP：把现实世界压缩成 5 个符号", "MDP 五元组", "下围棋时你只需要看当前棋盘格局，不需要回忆前 50 手怎么走来的", "M = (S, A, P, R, γ)", "EP01 奖励反馈"),
            (3, "贝尔曼方程直觉：今天的价值等于眼前得分加明天的潜力", "Bellman Equation", "选大学专业或买房：现在的总价值 = 当下收益 + 折扣 × 下一站的最好出路", "V(s) = E[r + γ·V(s')]", "EP02 MDP 五元组"),
            (4, "探索与利用困境：去老字号吃饭还是冒险探新店？", "Exploration vs Exploitation", "晚饭永远吃楼下那家面馆不会踩雷，但可能错过街角更好吃的神店", "a_t = argmax Q(a) (1-ε) / random (ε)", "EP03 贝尔曼方程"),
            (5, "动态规划、蒙特卡洛与 TD 差分：不用等期末考也能天天纠偏", "Temporal Difference (TD)", "预测今晚堵不堵车，不用开到终点才复盘，路过每个路口看一眼导航就能立刻修正估时", "V(s) ← V(s) + α[r + γV(s') − V(s)]", "EP03 贝尔曼方程"),
            (6, "Q-Learning 彻底拆解：一张打分表如何学会抄近路", "Q-Learning 离策略更新", "外卖骑手在脑中维护一张“每条路口耗时表”，跑 20 趟后自然找到最优近路", "Q(s,a) ← Q + α[r + γ·max Q(s',a') − Q]", "EP05 TD 时序差分"),
            (7, "从 Q-Table 到 DQN：状态空间爆炸时，为什么必须请出神经网络", "Deep Q-Network (DQN)", "象棋格子少能列 Excel 表，但玩星际争霸画面有百万像素，只能用神经网络当万能估值函数", "L(θ) = E[(r + γ·max Q(s',a';θ⁻) − Q(s,a;θ))²]", "EP06 Q-Learning"),
            (8, "策略梯度 REINFORCE：不打分了，直接把高分动作概率拉高", "Policy Gradient", "投篮进了就强化刚才的手腕发力记忆，没进就削弱它，无需给每个姿势算精确分值", "∇J(θ) = E[∇log π_θ(a|s) · G_t]", "EP07 DQN"),
            (9, "Actor-Critic 架构：演员只管上台演，评论家实时打分纠偏", "Actor-Critic 与优势函数 A(s,a)", "驾校学车：你是 Actor 管打方向盘，副驾教练是 Critic 随时指出这把打早了还是晚了", "A(s,a) = Q(s,a) − V(s)", "EP08 策略梯度"),
            (10, "PPO 近端策略优化：为什么步子迈太大容易把模型训崩", "PPO Clipped Surrogate", "调方向盘每次只能微调 ±20% 角度（Clip），既能纠偏又绝不会猛打方向翻车", "L^CLIP = E[min(r_t·A_t, clip(r_t,1-ε,1+ε)·A_t)]", "EP09 Actor-Critic"),
            (11, "RLHF 人类反馈强化学习：大模型是如何学会说人话的", "Reward Model + PPO 对齐", "写作文没有标准答案，先请人类老师给两篇作文排高低训出打分裁判，再用 PPO 练学生", "max E[R_φ(x,y) − β·KL(π_θ ‖ π_ref)]", "EP10 PPO"),
            (12, "DPO 直接偏好优化：砍掉奖励模型，能不能一步到位对齐？", "Direct Preference Optimization", "跳过单独培训阅卷老师，直接拿“好回答 vs 差回答”的对比样本去推高好答案概率", "L_DPO = −E[log σ(β log(π/π_ref)(y_w) − β log(π/π_ref)(y_l))]", "EP11 RLHF"),
            (13, "GRPO 与 DeepSeek-R1：砍掉 Critic 怎么训出深度推理能力", "Group Relative Policy Optimization", "同一道数学题让模型一口气答 8 份，只看组内谁答对、比平均分高多少，省掉一半显存", "A_i = (r_i − mean(r)) / std(r)", "EP10 PPO & EP11 RLHF"),
            (14, "世界模型 World Models：在脑海里先模拟一万次再动手", "Model-Based RL", "象棋大师落子前会在脑子里推演十步棋局，不用真把每一步都在现实里走崩一遍", "s'_{t+1} = f_ψ(s_t, a_t)", "EP02 MDP"),
            (15, "具身智能与 VLA：强化学习如何走进真实物理世界", "Sim2Real 与 VLA", "在仿真器里摔倒一百万次学会走路，再用领域随机化把肌肉记忆迁移到真实机器人身上", "a_t = π_VLA(Vision, Language, State)", "EP14 世界模型"),
        ],
    },
    {
        "id": "dl-transformer-map",
        "title": "图解深度学习与 Transformer（15 讲）",
        "domain": "深度学习",
        "tagline": "从梯度下降、反向传播到 QKV 自注意力、RoPE、KV Cache 与 MoE，彻底拆透现代深度学习骨架。",
        "target_audience": "AI 工程师、高校学生与想打牢深度学习底层的开发者",
        "terminology": {
            "Tensor": "张量（高维数组）",
            "Gradient ∇L": "梯度（损失增长最快的坡度方向）",
            "Attention": "注意力权重（Token 之间的关联打分）",
            "KV Cache": "推理阶段的键值缓存",
        },
        "episodes": [
            (1, "梯度下降与损失曲面：蒙眼下山如何最快走到山谷最低点", "Gradient Descent & Learning Rate", "大雾天在山坡找山谷：用脚感受哪边下坡最陡，学习率太大一步跨到对面山头，太小天黑也走不到", "θ_{t+1} = θ_t − η · ∇L(θ_t)", "无（合集开篇）"),
            (2, "反向传播直觉：链式法则如何把锅精准分给每一层权重", "Backpropagation", "一道菜做咸了，从端盘子倒查到炒菜、切配、买盐，每一环按贡献度分摊误差并微调", "∂L/∂w = (∂L/∂y) · (∂y/∂z) · (∂z/∂w)", "EP01 梯度下降"),
            (3, "激活函数为什么必须非线性？没有 ReLU 叠 100 层也白搭", "Activation & Non-linearity", "把十张白纸叠在一起画直线，结果还是一条直线；只有把纸折出折痕（ReLU），才能折出任意立体形状", "ReLU(x) = max(0, x)", "EP02 反向传播"),
            (4, "词嵌入 Embedding：为什么“国王−男人+女人≈王后”", "Vector Space & Embedding", "把每个词放进高维坐标城市，意思相近的词住在同一个小区，方向向量代表性别或时态关系", "cos(u, v) = (u · v) / (‖u‖ ‖v‖)", "EP03 激活函数"),
            (5, "Self-Attention 自注意力机制：一句话里每个词都在偷看谁", "Self-Attention 直觉", "读“猫追老鼠因为它很饿”，人脑瞬间把“它”连线到“猫”而不是“老鼠”，注意力矩阵就在干这件事", "Attention(Q,K,V) = softmax(QK^T / √d_k) V", "EP04 Embedding"),
            (6, "Q / K / V 矩阵终极类比：用图书馆检索拆解张量乘法", "Query / Key / Value", "Query 是你手里的借书单，Key 是书脊标签，点积算匹配度，Value 才是你最终搬回桌的书本内容", "Score = (X·W_Q)(X·W_K)^T / √d_k", "EP05 Self-Attention"),
            (7, "Multi-Head 多头注意力：为什么要雇 8 个视角各异的专家", "Multi-Head Attention", "读同一篇文章，1号专家专盯语法主谓，2号盯时间线索，3号盯情感反转，最后把笔记拼成完整理解", "MultiHead = Concat(head_1, …, head_h) W_O", "EP06 Q/K/V 矩阵"),
            (8, "位置编码进化史：从正弦波到 RoPE 旋转位置编码", "RoPE (Rotary Position Embedding)", "把每个词的向量当成时钟指针，第 n 个词就顺时针转 n 格，两个词的距离只取决于指针夹角差", "⟨R_m q, R_n k⟩ = f(q, k, m − n)", "EP05 Self-Attention"),
            (9, "残差连接与 LayerNorm：百层 Transformer 为什么不会梯度消失", "Residual & Pre-LN", "残差连接像在层层安检通道旁修了一条直通高速路，让信号和梯度无损直达底层", "y = x + Sublayer(LayerNorm(x))", "EP02 反向传播"),
            (10, "FFN 前馈网络：大模型到底把世界知识存放在哪一层？", "MLP / SwiGLU 知识键值库", "如果说 Attention 负责把上下文信息搬到桌上，FFN 就是大脑里的百科全书，负责按特征查出事实", "FFN(x) = (Swish(xW_1) ⊙ xW_3) W_2", "EP09 残差与归一化"),
            (11, "Decoder-Only 与因果掩码：为什么 GPT 只能往左看不能偷看未来", "Causal Attention Mask", "考试写作文不能偷看下一行参考答案，把注意力矩阵右上角全填成 −∞，softmax 后权重严格归零", "M_{ij} = −∞ (if j > i) else 0", "EP05 Self-Attention"),
            (12, "KV Cache 推理加速原理：省掉 90% 重复计算的显存账本", "KV Cache 空间换时间", "写长文每多写一个字，不需要把前面写过的一千字重新算一遍 Key/Value，直接查备忘录缓存就行", "Mem_KV = 2 · L · B · S · d_kv · bytes", "EP11 Causal Mask"),
            (13, "MoE 混合专家架构：只唤醒 10% 参数，为什么反而又快又强", "Mixture of Experts", "综合医院不需要所有科室医生一起给你看病，分诊台（Router）只派最对口的 2 位专家接诊", "y = Σ_{i∈TopK} G(x)_i · E_i(x)", "EP10 FFN 架构"),
            (14, "LoRA 微调原理：不动原权重，只贴两张极薄的低秩便利贴", "Low-Rank Adaptation", "改一本百科全书不用整本重印，只需把改动量拆成两个极瘦矩阵 A×B 贴在旁边，参数量暴降 99%", "W' = W_0 + B·A  (r ≪ d)", "EP01 梯度下降"),
            (15, "Diffusion 扩散与 Flow Matching：如何从纯噪声里雕出高清图", "Denoising Diffusion", "先学着把一张照片一步步撒满雪花噪点，再训练神经网络反向一步步把噪点擦干净还原画面", "L = E[‖ε − ε_θ(x_t, t)‖²]", "EP02 反向传播"),
        ],
    },
    {
        "id": "modern-ai-agent",
        "title": "现代大模型与 AI Agent 前沿（12 讲）",
        "domain": "大模型与Agent",
        "tagline": "拆解 Reasoning 推理模型、Context Engineering、MCP 协议、RAG 与多智能体工程架构。",
        "target_audience": "AI 应用开发者、产品经理与前沿技术追踪者",
        "terminology": {
            "Agent": "具备感知、规划、调用工具与记忆循环的自主系统",
            "MCP": "Model Context Protocol 模型上下文统一协议",
            "Test-Time Compute": "推理阶段追加思考算力换取更高准确率",
        },
        "episodes": [
            (1, "Scaling Law 新阶段：从拼训练算力转向拼推理思考时间", "Test-Time Compute", "以前是考前疯狂刷题背答案（Pre-training），现在是考场上给足草稿纸慢慢验算（Inference Scaling）", "Perf ∝ f(C_train, C_inference)", "无（合集开篇）"),
            (2, "Reasoning 推理模型揭秘：思维链如何涌现自我纠错能力", "Aha Moment & Long CoT", "普通模型脱口而出容易说错，推理模型先在草稿本里试错、推翻、验算，再把最终答案誊写出来", "P(y|x) = Σ_z P(z|x) P(y|x,z)", "EP01 推理扩展"),
            (3, "Context Engineering 上下文工程：为什么 Prompt 只是冰山一角", "Context Window 管理", "上下文窗口不是无限垃圾桶而是有限的手术台：把最关键的病历、工具和记忆精准摆到台面上", "Quality = f(Relevance, Signal/Noise)", "EP02 推理模型"),
            (4, "RAG 检索增强生成：给大模型配外挂知识库的正确拆解姿势", "Hybrid Search + Rerank", "闭卷考试容易胡编，开卷考试先按目录（向量+关键词）翻到最准的 3 页，再精排后作答", "Score = α·BM25 + (1−α)·Cosine(q, d)", "EP03 上下文工程"),
            (5, "Tool Use 与 Function Calling：大模型如何长出操作软件的双手", "Structured Tool Calling", "大模型自己不会算复杂账、查天气，但它学会了填一张标准工单 JSON 交给外部程序执行再看结果", "ToolCall = {name, arguments} → Observation", "EP03 上下文工程"),
            (6, "MCP 协议深度图解：为什么说它是 AI 世界的 USB-C 接口", "Model Context Protocol", "过去 M 个模型连 N 个工具要写 M×N 套胶水代码，MCP 统一协议后变成 M+N，即插即用", "Complexity: O(M×N) → O(M+N)", "EP05 Function Calling"),
            (7, "ReAct 与 Agent 闭环：观察、思考、行动、验证的工程循环", "ReAct Loop", "像侦探破案：先看线索（Observe），推理下一步（Thought），去查证（Action），不对就换方向循环", "s_{t+1} = Step(Thought_t, Action_t, Obs_t)", "EP05 Tool Use"),
            (8, "Multi-Agent 多智能体协作：为什么一个万能助手不如分工小队", "Orchestrator-Worker Pattern", "让一个人既写代码又当测试又做产品经理容易盲区，拆成独立上下文的主编/执行/审稿人互审质量暴涨", "Output = Review(Execute(Plan(Goal)))", "EP07 ReAct 循环"),
            (9, "AI 长期记忆架构：工作记忆、情景记忆与语义图谱怎么配合", "Agent Memory Hierarchy", "电脑分寄存器、内存和硬盘；Agent 同样分当前窗口、历史事件日志与提炼后的用户画像库", "Mem = Working ∪ Episodic ∪ Semantic", "EP03 上下文工程"),
            (10, "模型量化与端侧推理：FP16 到 INT4 如何塞进个人电脑", "Quantization (GPTQ / AWQ / GGUF)", "把精密游标卡尺换算成够用的毫米刻度尺，保留 1% 最敏感权重不压缩，显存直接砍掉 75%", "q = round(x / scale) + zero_point", "EP01 Scaling Law"),
            (11, "Eval 评测驱动开发：没有评测集，改 Prompt 就像蒙眼调参", "LLM-as-a-Judge & Regression Eval", "每次改 Prompt 觉得变好了其实可能把旧场景改崩了，必须像软件单测一样跑自动打分回归集", "Pass@k = 1 − C(n−c, k) / C(n, k)", "EP07 Agent 闭环"),
            (12, "从对话助手到自主数字员工：AI 工作流的终局形态", "Autonomous Workflows & Human-in-the-Loop", "人类不再亲手搬砖，而是定目标、设约束、在关键闸口点“批准”，把重复执行彻底交给流水线", "Value = Human_Judgment × AI_Throughput", "EP08 & EP11"),
        ],
    },
]


def seed_builtin_series(db_path: Path = DB_PATH) -> dict:
    s_count = 0
    e_count = 0
    for item in BUILTIN_SERIES:
        upsert_series(
            item["id"],
            title=item["title"],
            domain=item["domain"],
            tagline=item["tagline"],
            target_audience=item["target_audience"],
            terminology=item.get("terminology"),
            db_path=db_path,
        )
        s_count += 1
        for ep_no, title, concept, analogy, formula, prereq in item["episodes"]:
            added = add_episode(
                item["id"],
                ep_no=ep_no,
                title=title,
                core_concept=concept,
                intuition_analogy=analogy,
                key_formula=formula,
                prerequisites=prereq,
                db_path=db_path,
            )
            if added:
                e_count += 1
    return {"series": s_count, "episodes_added": e_count}


PLANNER_PROMPT = """你是顶级 AI/计算机课程架构师（对标 3Blue1Brown 与吴恩达课程体系）。
请根据用户输入的硬核主题与集数要求，规划一套逻辑严密、循序渐进、可以一集一集做到底的连载合集大纲。
每集必须包含：
1. 清晰的递进标题（ep_no 从 1 开始连续递增）；
2. core_concept：本集唯一聚焦的核心技术概念；
3. intuition_analogy：一个绝妙的日常生活直觉类比；
4. key_formula：本集最核心的 1 条数学公式或结构表达（纯文本/Unicode 数学符号，如 θ_{t+1} = θ_t − η∇L）；
5. prerequisites：承接上一集的前置知识。
请严格只返回一个符合 JSON Schema 的 JSON 对象：
"""


def plan_custom_series(
    *,
    topic: str,
    domain: SeriesDomain,
    episode_count: int,
    settings: AppSettings,
    db_path: Path = DB_PATH,
) -> dict:
    cfg = settings.text_llm
    if not cfg.api_key.strip():
        raise RuntimeError("请先在「模型与 API 配置」页面填写文本模型 API Key")
    schema = PlannedSeries.model_json_schema()
    options: dict = {"max_tokens": cfg.max_tokens}
    if cfg.json_mode:
        options["response_format"] = {"type": "json_object"}
    if cfg.reasoning_effort:
        options["reasoning_effort"] = cfg.reasoning_effort

    with OpenAI(
        api_key=cfg.api_key.strip(),
        base_url=cfg.base_url.strip() or "https://api.openai.com/v1",
        timeout=120,
        max_retries=1,
    ) as client:
        res = client.chat.completions.create(
            model=cfg.model.strip(),
            messages=[
                {"role": "system", "content": PLANNER_PROMPT + json.dumps(schema, ensure_ascii=False)},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"合集主题": topic.strip(), "领域": domain, "规划集数": episode_count},
                        ensure_ascii=False,
                    ),
                },
            ],
            **options,
        )
    if not res.choices or not res.choices[0].message.content:
        raise ValueError("模型未返回合集大纲内容")
    raw_text = res.choices[0].message.content.strip()
    if raw_text.startswith("```"):
        raw_text = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", raw_text).strip()
    planned = PlannedSeries.model_validate(json.loads(raw_text))
    sid = f"series-{uuid4().hex[:8]}"
    upsert_series(
        sid,
        title=planned.title,
        domain=planned.domain,
        tagline=planned.tagline,
        target_audience=planned.target_audience,
        db_path=db_path,
    )
    for ep in planned.episodes:
        add_episode(
            sid,
            ep_no=ep.ep_no,
            title=ep.title,
            core_concept=ep.core_concept,
            intuition_analogy=ep.intuition_analogy,
            key_formula=ep.key_formula,
            prerequisites=ep.prerequisites,
            db_path=db_path,
        )
    return {"series_id": sid, "title": planned.title, "episode_count": len(planned.episodes)}
