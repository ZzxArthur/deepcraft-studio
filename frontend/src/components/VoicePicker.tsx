import { useEffect, useRef, useState } from 'react'
import { Check, Cpu, Loader2, Play, Square, Trash2, Volume2 } from 'lucide-react'
import {
  api,
  toast,
  type LocalTTSStatus,
  type TTSProvider,
  type VoiceProfile,
} from '../api'

const SAMPLE_PROMPTS = [
  {
    label: '强化学习开场',
    text: '欢迎来到从零讲透强化学习，今天用蒙眼走迷宫，一口气讲透 MDP 与奖励折扣公式。',
  },
  {
    label: 'Transformer 公式',
    text: '注意力机制的核心其实很简单：用 Query 去匹配 Key，再按 Softmax 权重把 Value 加权求和。',
  },
  {
    label: '元气开场招呼',
    text: '嗨大家好！这期我们来拆解 DeepSeek-R1 里的 GRPO 算法，三分钟把直觉和公式都看懂！',
  },
]

type VoicePickerProps = {
  provider: TTSProvider
  selectedVoice: string
  qwenVoices: VoiceProfile[]
  edgeVoices: VoiceProfile[]
  openaiVoices: VoiceProfile[]
  qwenSpeed: number
  qwenLanguage: string
  qwenDevice: 'auto' | 'cuda' | 'cpu'
  edgeRate: string
  ttsStatus?: LocalTTSStatus
  compact?: boolean
  onSelectProvider: (provider: TTSProvider) => void
  onSelectVoice: (provider: TTSProvider, voiceId: string) => void
  onStatusUpdated?: (status: LocalTTSStatus) => void
}

export default function VoicePicker({
  provider,
  selectedVoice,
  qwenVoices,
  edgeVoices,
  openaiVoices,
  qwenSpeed,
  qwenLanguage,
  qwenDevice,
  edgeRate,
  ttsStatus,
  compact = false,
  onSelectProvider,
  onSelectVoice,
  onStatusUpdated,
}: VoicePickerProps) {
  const [previewText, setPreviewText] = useState(SAMPLE_PROMPTS[0].text)
  const [loadingId, setLoadingId] = useState('')
  const [playingKey, setPlayingKey] = useState('')
  const [audioUrl, setAudioUrl] = useState('')
  const [audioMeta, setAudioMeta] = useState<{ label: string; duration: number } | null>(null)
  const [unloading, setUnloading] = useState(false)
  const audioRef = useRef<HTMLAudioElement | null>(null)

  const list =
    provider === 'local_qwen'
      ? qwenVoices
      : provider === 'edge'
        ? edgeVoices
        : openaiVoices

  const displayedList = compact ? list.slice(0, 6) : list

  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause()
      }
    }
  }, [])

  function stopAudio() {
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
    }
    setPlayingKey('')
  }

  async function audition(voice: VoiceProfile) {
    const key = `${provider}:${voice.id}`
    if (playingKey === key) {
      stopAudio()
      return
    }
    stopAudio()
    setLoadingId(key)
    try {
      const res = await api<{
        audio_url: string
        duration: number
        tts_status?: LocalTTSStatus
      }>('/api/tts/preview', {
        method: 'POST',
        body: JSON.stringify({
          provider,
          voice: voice.id,
          text: previewText.trim() || SAMPLE_PROMPTS[0].text,
          speed: qwenSpeed,
          edge_rate: edgeRate,
          language: qwenLanguage,
          device: qwenDevice,
        }),
      })
      if (res.tts_status && onStatusUpdated) {
        onStatusUpdated(res.tts_status)
      }
      setAudioUrl(res.audio_url)
      setAudioMeta({ label: voice.name, duration: res.duration })
      setPlayingKey(key)
      window.setTimeout(() => {
        if (audioRef.current) {
          audioRef.current.src = res.audio_url
          void audioRef.current.play().catch(() => {
            // browser autoplay policy fallback: user can click play on control bar
          })
        }
      }, 30)
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setLoadingId('')
    }
  }

  async function handleUnload() {
    setUnloading(true)
    try {
      const res = await api<LocalTTSStatus>('/api/tts/unload', { method: 'POST' })
      onStatusUpdated?.(res)
      toast('已释放本地语音模型占用的显存')
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setUnloading(false)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 13 }}>
      <div className="between">
        <div className="tabs">
          <button
            type="button"
            className={'tab ' + (provider === 'local_qwen' ? 'active' : '')}
            onClick={() => onSelectProvider('local_qwen')}
          >
            本地开源 Qwen3-TTS（Apache 2.0 可商用 · 推荐）
          </button>
          <button
            type="button"
            className={'tab ' + (provider === 'edge' ? 'active' : '')}
            onClick={() => onSelectProvider('edge')}
          >
            免费云端 Edge-TTS
          </button>
          <button
            type="button"
            className={'tab ' + (provider === 'openai' ? 'active' : '')}
            onClick={() => onSelectProvider('openai')}
          >
            OpenAI TTS API
          </button>
        </div>

        {provider === 'local_qwen' && ttsStatus && (
          <div className="row" style={{ gap: 6 }}>
            <span className={'pill ' + (ttsStatus.model_ready ? 'emerald' : 'amber')}>
              <Cpu size={12} />
              {ttsStatus.cuda_available
                ? `${ttsStatus.gpu_name.replace('NVIDIA GeForce ', '')} · 空余 ${ttsStatus.vram_free_gb} GB`
                : 'CPU 模式'}
            </span>
            <span className={'pill ' + (ttsStatus.loaded ? 'blue' : '')}>
              {ttsStatus.loaded ? `已加载 (${ttsStatus.loaded_device})` : ttsStatus.model_ready ? '模型就绪 · 按需加载' : '待下载权重'}
            </span>
            {ttsStatus.loaded && (
              <button
                type="button"
                className="btn small"
                disabled={unloading}
                onClick={() => void handleUnload()}
              >
                <Trash2 size={12} />
                {unloading ? '释放中…' : '释放显存'}
              </button>
            )}
          </div>
        )}
      </div>

      {!compact && (
        <div className="field">
          <div className="between">
            <label>试听文本（可随便改写你想测的公式或专业词）</label>
            <div className="row" style={{ gap: 6 }}>
              {SAMPLE_PROMPTS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className="btn small"
                  style={{ padding: '3px 9px', fontSize: 11.5 }}
                  onClick={() => setPreviewText(p.text)}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          <input
            type="text"
            value={previewText}
            onChange={(e) => setPreviewText(e.target.value)}
            placeholder="输入任意中文/英文混合文本，点下方音色卡片的「试听」立即听效果"
          />
        </div>
      )}

      <div className="voice-grid">
        {displayedList.map((v) => {
          const isSelected = selectedVoice === v.id
          const key = `${provider}:${v.id}`
          const isLoading = loadingId === key
          const isPlaying = playingKey === key
          return (
            <div
              key={v.id}
              className={'voice-card' + (isSelected ? ' active' : '') + (isPlaying ? ' playing' : '')}
              onClick={() => onSelectVoice(provider, v.id)}
            >
              <div className="between" style={{ gap: 8, alignItems: 'flex-start', flexWrap: 'nowrap' }}>
                <div className="voice-name">{v.name}</div>
                {isSelected && (
                  <span className="pill dark" style={{ padding: '2px 8px', flexShrink: 0 }}>
                    <Check size={12} />
                    已选
                  </span>
                )}
              </div>
              <div className="row" style={{ gap: 5 }}>
                <span className={'pill ' + (v.tag.includes('推荐') || v.tag.includes('二次元') ? 'blue' : 'emerald')}>
                  {v.tag}
                </span>
                <span className="pill">{v.lang}</span>
              </div>

              <div className="voice-desc">{v.desc}</div>

              <div className="between" style={{ marginTop: 2 }}>
                <span style={{ fontSize: 11.5, fontFamily: 'var(--mono)', color: '#64748b' }}>
                  {v.id}
                </span>
                <button
                  type="button"
                  className={'btn small ' + (isPlaying ? 'emerald' : '')}
                  disabled={Boolean(loadingId) && !isLoading}
                  onClick={(e) => {
                    e.stopPropagation()
                    void audition(v)
                  }}
                >
                  {isLoading ? (
                    <>
                      <Loader2 size={13} className="spin" />
                      合成试听…
                    </>
                  ) : isPlaying ? (
                    <>
                      <Square size={12} />
                      停止
                    </>
                  ) : (
                    <>
                      <Play size={12} />
                      试听
                    </>
                  )}
                </button>
              </div>
            </div>
          )
        })}
      </div>

      {audioUrl && audioMeta && (
        <div className="voice-player">
          <div className="row" style={{ gap: 8 }}>
            <Volume2 size={16} color="#38bdf8" />
            <strong style={{ fontSize: 13 }}>{audioMeta.label}</strong>
            <span className="pill dark">{audioMeta.duration.toFixed(1)}s</span>
          </div>
          <audio
            ref={audioRef}
            src={audioUrl}
            controls
            onEnded={() => setPlayingKey('')}
            onPause={() => setPlayingKey('')}
          />
        </div>
      )}
    </div>
  )
}
