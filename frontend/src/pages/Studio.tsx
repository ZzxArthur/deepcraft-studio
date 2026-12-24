import { useEffect, useState } from 'react'
import { ArrowLeft, Cpu, Monitor, Play, Settings2, Smartphone, Volume2, X } from 'lucide-react'
import {
  api,
  toast,
  type EpisodeItem,
  type JobState,
  type LocalTTSStatus,
  type Overview,
  type SeriesDomain,
  type SeriesItem,
  type TTSProvider,
  type VideoAspect,
  type VoiceProfile,
} from '../api'
import VoicePicker from '../components/VoicePicker'

const DOMAINS: SeriesDomain[] = ['强化学习', '深度学习', '大模型与Agent', 'AI前沿']

type StudioVoiceBundle = {
  settings: {
    tts: {
      provider: TTSProvider
      qwen_voice: string
      qwen_language: string
      qwen_speed: number
      qwen_device: 'auto' | 'cuda' | 'cpu'
      edge_voice: string
      edge_rate: string
      openai_voice: string
    }
  }
  presets: {
    qwen_voices: VoiceProfile[]
    edge_voices: VoiceProfile[]
    openai_voices: VoiceProfile[]
  }
  tts_status?: LocalTTSStatus
}

export default function Studio({
  overview,
  picked,
  onClearPicked,
  onBackToSeries,
  onOpenSettings,
  onVoiceChanged,
  onFinished,
}: {
  overview?: Overview
  picked: { series: SeriesItem; episode: EpisodeItem } | null
  onClearPicked: () => void
  onBackToSeries: () => void
  onOpenSettings: () => void
  onVoiceChanged: () => void
  onFinished: (projectId: string) => void
}) {
  const [customTitle, setCustomTitle] = useState('')
  const [domain, setDomain] = useState<SeriesDomain>('强化学习')
  const [extraNote, setExtraNote] = useState('')
  const [aspect, setAspect] = useState<VideoAspect>('16:9')
  const [makeCards, setMakeCards] = useState(true)
  const [makeVideo, setMakeVideo] = useState(true)
  const [mock, setMock] = useState(false)
  const [job, setJob] = useState<JobState | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [voiceCfg, setVoiceCfg] = useState<StudioVoiceBundle | null>(null)

  useEffect(() => {
    void api<StudioVoiceBundle>('/api/settings')
      .then(setVoiceCfg)
      .catch(() => {})
  }, [])

  async function quickSwitchVoice(prov: TTSProvider, voiceId: string) {
    setVoiceCfg((prev) => {
      if (!prev) return prev
      const copy = structuredClone(prev)
      copy.settings.tts.provider = prov
      if (prov === 'local_qwen') copy.settings.tts.qwen_voice = voiceId
      else if (prov === 'edge') copy.settings.tts.edge_voice = voiceId
      else copy.settings.tts.openai_voice = voiceId
      return copy
    })
    try {
      const res = await api<{ tts_voice_label: string }>('/api/tts/voice', {
        method: 'PUT',
        body: JSON.stringify({ provider: prov, voice: voiceId }),
      })
      onVoiceChanged()
      toast(`已切换配音音色：${res.tts_voice_label}`)
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  useEffect(() => {
    if (overview?.default_aspect) setAspect(overview.default_aspect)
  }, [overview])

  useEffect(() => {
    if (!job || job.status !== 'running') return
    const timer = window.setInterval(async () => {
      try {
        const next = await api<JobState>(`/api/jobs/${job.id}`)
        setJob(next)
        if (next.status === 'success' && next.project_id) {
          toast('本集算法动画视频与科技图解制作完成！')
          onFinished(next.project_id)
        } else if (next.status === 'failed') {
          toast(next.error || '生成失败，请查看日志', 'error')
        }
      } catch {
        // ignore transient poll errors
      }
    }, 1500)
    return () => window.clearInterval(timer)
  }, [job, onFinished])

  async function startRun() {
    if (!picked && !customTitle.trim()) {
      toast('请先从「连载合集大纲」选择一集，或输入自定义技术主题', 'error')
      return
    }
    if (!makeCards && !makeVideo) {
      toast('请至少勾选一种输出形态', 'error')
      return
    }
    setSubmitting(true)
    try {
      const started = await api<JobState>('/api/run', {
        method: 'POST',
        body: JSON.stringify({
          episode_id: picked?.episode.id ?? null,
          custom_title: picked ? '' : customTitle.trim(),
          domain: picked ? picked.series.domain : domain,
          extra_note: extraNote.trim(),
          aspect,
          make_cards: makeCards,
          make_video: makeVideo,
          mock,
        }),
      })
      setJob(started)
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>单集双出制作台</h1>
          <p>同一集脚本同步产出：3Blue1Brown 逐帧算法动画 MP4 + Jay Alammar 科技图解系列卡片与深度长文。</p>
        </div>
        <div className="row">
          <button className="btn" onClick={onBackToSeries}>
            <ArrowLeft size={15} />
            返回合集大纲选集
          </button>
          <button className="btn" onClick={onOpenSettings}>
            <Settings2 size={15} />
            模型：{overview?.text_model || '未配置'}
          </button>
        </div>
      </div>

      <section className="card">
        <h2>
          <Cpu size={18} />
          当前制作内容
        </h2>
        {picked ? (
          <div className="scene-box">
            <div className="between">
              <div className="row">
                <span className="pill dark">
                  EP{String(picked.episode.ep_no).padStart(2, '0')} / {picked.series.total_eps}
                </span>
                <span className="pill blue">{picked.series.title}</span>
                <strong>{picked.episode.title}</strong>
              </div>
              <button className="btn small" onClick={onClearPicked}>
                <X size={14} />
                改用自定义主题
              </button>
            </div>
            {picked.episode.intuition_analogy && (
              <div style={{ fontSize: 13.5, color: '#334155' }}>
                直觉类比：{picked.episode.intuition_analogy}
              </div>
            )}
            {picked.episode.key_formula && (
              <div className="ep-formula">{picked.episode.key_formula}</div>
            )}
          </div>
        ) : (
          <div className="grid-2">
            <div className="field">
              <label>自定义技术主题</label>
              <input
                type="text"
                placeholder="例如：GRPO 算法彻底拆解：DeepSeek-R1 如何省掉 Critic 网络"
                value={customTitle}
                onChange={(e) => setCustomTitle(e.target.value)}
              />
            </div>
            <div className="field">
              <label>所属领域</label>
              <select value={domain} onChange={(e) => setDomain(e.target.value as SeriesDomain)}>
                {DOMAINS.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
          </div>
        )}

        <div className="field">
          <label>导演补充要求（选填）</label>
          <input
            type="text"
            placeholder="例如：重点讲清楚公式里 γ 的物理含义，并对比一下 PPO 与 GRPO 的显存差异"
            value={extraNote}
            onChange={(e) => setExtraNote(e.target.value)}
          />
        </div>
      </section>

      {voiceCfg && (
        <section className="card">
          <div className="between">
            <h2>
              <Volume2 size={18} />
              配音音色快选与试听
            </h2>
            <button type="button" className="btn small" onClick={onOpenSettings}>
              全部音色与自定义试听文案 →
            </button>
          </div>
          <VoicePicker
            compact
            provider={voiceCfg.settings.tts.provider}
            selectedVoice={
              voiceCfg.settings.tts.provider === 'local_qwen'
                ? voiceCfg.settings.tts.qwen_voice
                : voiceCfg.settings.tts.provider === 'edge'
                  ? voiceCfg.settings.tts.edge_voice
                  : voiceCfg.settings.tts.openai_voice
            }
            qwenVoices={voiceCfg.presets.qwen_voices}
            edgeVoices={voiceCfg.presets.edge_voices}
            openaiVoices={voiceCfg.presets.openai_voices}
            qwenSpeed={voiceCfg.settings.tts.qwen_speed}
            qwenLanguage={voiceCfg.settings.tts.qwen_language}
            qwenDevice={voiceCfg.settings.tts.qwen_device}
            edgeRate={voiceCfg.settings.tts.edge_rate}
            ttsStatus={voiceCfg.tts_status}
            onSelectProvider={(prov) => {
              const firstVoice =
                prov === 'local_qwen'
                  ? voiceCfg.settings.tts.qwen_voice || voiceCfg.presets.qwen_voices[0]?.id || 'Vivian'
                  : prov === 'edge'
                    ? voiceCfg.settings.tts.edge_voice || voiceCfg.presets.edge_voices[0]?.id || 'zh-CN-XiaoyiNeural'
                    : voiceCfg.settings.tts.openai_voice || 'nova'
              void quickSwitchVoice(prov, firstVoice)
            }}
            onSelectVoice={(prov, voiceId) => void quickSwitchVoice(prov, voiceId)}
            onStatusUpdated={(st) => setVoiceCfg((prev) => (prev ? { ...prev, tts_status: st } : prev))}
          />
        </section>
      )}

      <section className="card">
        <h2>视频画幅与一源双出配置</h2>
        <div className="row">
          <button
            className={'btn ' + (aspect === '16:9' ? 'primary' : '')}
            onClick={() => setAspect('16:9')}
          >
            <Monitor size={16} />
            16:9 横屏（推荐 · B站 / 视频号 / 公式与网格最清晰）
          </button>
          <button
            className={'btn ' + (aspect === '9:16' ? 'primary' : '')}
            onClick={() => setAspect('9:16')}
          >
            <Smartphone size={16} />
            9:16 竖屏（抖音 / 小红书视频）
          </button>
        </div>

        <div className="row">
          <label className={'toggle-box ' + (makeVideo ? 'on' : '')}>
            <input type="checkbox" checked={makeVideo} onChange={(e) => setMakeVideo(e.target.checked)} />
            <div>
              <strong>3Blue1Brown 逐帧算法动画视频（MP4）</strong>
              <span>网格世界 / 神经网络 / Attention 矩阵 / 损失曲线 / 彩色公式拆解 + 沉稳解说字幕</span>
            </div>
          </label>
          <label className={'toggle-box ' + (makeCards ? 'on' : '')}>
            <input type="checkbox" checked={makeCards} onChange={(e) => setMakeCards(e.target.checked)} />
            <div>
              <strong>Jay Alammar 科技图解系列（7 张 3:4 卡 + 长文）</strong>
              <span>清透科技网格架构图 + 小红书/B站文案 + 公众号/知乎富文本长文</span>
            </div>
          </label>
          <label className={'toggle-box ' + (mock ? 'on' : '')}>
            <input type="checkbox" checked={mock} onChange={(e) => setMock(e.target.checked)} />
            <div>
              <strong>离线演示模式（0 费用测试）</strong>
              <span>不调用大模型，快速验证动画渲染与排版效果</span>
            </div>
          </label>
        </div>

        <div className="between">
          <span style={{ fontSize: 13, color: '#64748b' }}>
            {mock
              ? '离线演示模式：跳过大模型 API，本地渲染完整演示动画与图解。'
              : `将调用 ${overview?.text_model || '已配置模型'} 编写分镜，并在本地逐帧渲染 ${aspect} 算法动画。`}
          </span>
          <button
            className="btn primary"
            disabled={submitting || job?.status === 'running'}
            onClick={() => void startRun()}
          >
            <Play size={16} />
            {job?.status === 'running' ? '正在逐帧渲染动画与图解…' : '开始制作本集（视频 + 图解双出）'}
          </button>
        </div>
      </section>

      {job && (
        <section className="card">
          <div className="between">
            <h2>
              实时制作日志：
              <span
                className={
                  'pill ' + (job.status === 'success' ? 'emerald' : job.status === 'failed' ? 'amber' : 'blue')
                }
              >
                {job.status === 'running' ? `运行中 · ${job.stage}` : job.status === 'success' ? '已完成' : '失败'}
              </span>
            </h2>
            {job.project_id && (
              <button className="btn emerald small" onClick={() => onFinished(job.project_id!)}>
                立刻前往成品对比室查看 →
              </button>
            )}
          </div>
          <div className="log-box">
            {job.logs.length ? job.logs.map((line, i) => <div key={i}>{line}</div>) : '任务已启动…'}
          </div>
        </section>
      )}
    </>
  )
}
