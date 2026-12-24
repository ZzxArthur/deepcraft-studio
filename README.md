# DeepCraft · AI 硬核知识合集工坊

随便做着玩的，用作纪念。

把强化学习、深度学习、大模型与 AI Agent 这类知识做成连载合集，顺手拼了一个本地小工作台：同一份讲稿可以导出 3Blue1Brown 风格的逐帧算法动画视频（16:9 / 9:16），也可以导出科技图解卡片和长文，配音支持 Edge-TTS、OpenAI TTS 和本地 Qwen3-TTS。

## 跑一下

需要 Python 3.11+、Node.js 20+ 和系统 `ffmpeg`（Linux 渲染中文建议装好 Noto CJK 字体）。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium
npm ci --prefix frontend
npm run build --prefix frontend
kfactory seed
kfactory serve --port 8100
```

打开 [本地工作台](http://127.0.0.1:8100)，在设置页填自己的 DeepSeek / OpenAI 兼容 API 就能用。想不调模型直接看离线演示，可以跑：

```bash
kfactory run --episode 1 --mock
```

> 如需使用本地 Qwen3-TTS 配音，额外安装 `qwen-tts`、`torch`、`soundfile` 并将模型放到 `models/Qwen3-TTS-12Hz-0.6B-CustomVoice`，否则直接在设置页切到免费 Edge-TTS 即可。
