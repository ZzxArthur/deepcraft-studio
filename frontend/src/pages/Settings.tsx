import { useEffect, useState } from 'react'
import { CheckCircle2, Cpu, RefreshCw, Save, Volume2 } from 'lucide-react'
import {
  api,
  toast,
  type LocalTTSStatus,
  type TTSProvider,
  type VideoAspect,
  type VoiceProfile,
} from '../api'
import VoicePicker from '../components/VoicePicker'

type SettingsPayload = {
  settings: {
    brand_name: string
    author_name: string
    default_aspect: VideoAspect
    chromium_path: string
    text_llm: {
      provider: 'deepseek' | 'openai' | 'custom'
      base_url: string
      api_key: string
      api_key_masked: string
      has_api_key: boolean
      model: string
      reasoning_effort: '' | 'low' | 'medium' | 'high'
      max_tokens: number
      json_mode: boolean
    }
    tts: {
      provider: TTSProvider
      qwen_voice: string
      qwen_language: string
      qwen_speed: number
      qwen_device: 'auto' | 'cuda' | 'cpu'
      qwen_model_dir: string
      edge_voice: string
      edge_rate: string
      openai_base_url: string
      openai_api_key: string
      openai_api_key_masked: string
      has_openai_api_key: boolean
      openai_model: string
      openai_voice: string
    }
  }
  presets: {
    text_providers: Record<string, { label: string; base_url: string; models: string[] }>
    qwen_voices: VoiceProfile[]
    edge_voices: VoiceProfile[]
    openai_voices: VoiceProfile[]
  }
  tts_status?: LocalTTSStatus
}

export default function Settings({ onSaved }: { onSaved: () => void }) {
  const [data, setData] = useState<SettingsPayload | null>(null)
  const [remoteModels, setRemoteModels] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [loadingModels, setLoadingModels] = useState(false)

  useEffect(() => {
    void api<SettingsPayload>('/api/settings')
      .then(setData)
      .catch((e) => toast((e as Error).message, 'error'))
  }, [])

  if (!data) return <div className="card empty">正在读取配置…</div>
  const { settings, presets } = data

  function patch(updater: (draft: SettingsPayload['settings']) => void) {
    setData((prev) => {
      if (!prev) return prev
      const copy = structuredClone(prev)
      updater(copy.settings)
      return copy
    })
  }

  function applyProvider(provider: 'deepseek' | 'openai' | 'custom') {
    const preset = presets.text_providers[provider]
    patch((s) => {
      s.text_llm.provider = provider
      if (preset?.base_url) s.text_llm.base_url = preset.base_url
      if (preset?.models.length) s.text_llm.model = preset.models[0]
    })
    setRemoteModels([])
  }

  async function save() {
    setSaving(true)
    try {
      const res = await api<{ settings: SettingsPayload['settings'] }>('/api/settings', {
        method: 'PUT',
        body: JSON.stringify(settings),
      })
      setData((prev) => (prev ? { ...prev, settings: res.settings } : prev))
      onSaved()
      toast('模型、音色与 API 配置已保存并立即生效')
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setSaving(false)
    }
  }

  async function testConnection() {
    setTesting(true)
    try {
      const res = await api<{ ok: boolean; model: string; reply: string }>('/api/settings/test', {
        method: 'POST',
        body: JSON.stringify({
          base_url: settings.text_llm.base_url,
          api_key: settings.text_llm.api_key,
          model: settings.text_llm.model,
          reasoning_effort: settings.text_llm.reasoning_effort,
        }),
      })
      toast(`连通成功！${res.model} 回复：${res.reply}`)
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setTesting(false)
    }
  }

  async function fetchModels() {
    setLoadingModels(true)
    try {
      const res = await api<{ models: string[] }>('/api/settings/models', {
        method: 'POST',
        body: JSON.stringify({
          base_url: settings.text_llm.base_url,
          api_key: settings.text_llm.api_key,
        }),
      })
      setRemoteModels(res.models)
      toast(`已拉取 ${res.models.length} 个可用模型`)
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setLoadingModels(false)
    }
  }

  const presetModels = presets.text_providers[settings.text_llm.provider]?.models || []
  const modelChoices = Array.from(new Set([settings.text_llm.model, ...remoteModels, ...presetModels].filter(Boolean)))
  const currentVoice =
    settings.tts.provider === 'local_qwen'
      ? settings.tts.qwen_voice
      : settings.tts.provider === 'edge'
        ? settings.tts.edge_voice
        : settings.tts.openai_voice

  return (
    <>
      <div className="page-head">
        <div>
          <h1>模型、音色与 API 配置中心</h1>
          <p>支持网页端切换大模型、本地开源可商用 Qwen3-TTS 音色并实时点击试听。</p>
        </div>
        <button className="btn primary" disabled={saving} onClick={() => void save()}>
          <Save size={16} />
          {saving ? '保存中…' : '保存配置'}
        </button>
      </div>

      <section className="card">
        <div className="between">
          <h2>
            <Volume2 size={18} />
            1. 语音解说引擎、音色选择与在线试听
          </h2>
          <span className="pill emerald">点击卡片选音色 · 点击「试听」即时播放</span>
        </div>

        <VoicePicker
          provider={settings.tts.provider}
          selectedVoice={currentVoice}
          qwenVoices={presets.qwen_voices}
          edgeVoices={presets.edge_voices}
          openaiVoices={presets.openai_voices}
          qwenSpeed={settings.tts.qwen_speed}
          qwenLanguage={settings.tts.qwen_language}
          qwenDevice={settings.tts.qwen_device}
          edgeRate={settings.tts.edge_rate}
          ttsStatus={data.tts_status}
          onSelectProvider={(prov) => patch((s) => { s.tts.provider = prov })}
          onSelectVoice={(prov, voiceId) =>
            patch((s) => {
              s.tts.provider = prov
              if (prov === 'local_qwen') s.tts.qwen_voice = voiceId
              else if (prov === 'edge') s.tts.edge_voice = voiceId
              else s.tts.openai_voice = voiceId
            })
          }
          onStatusUpdated={(st) => setData((prev) => (prev ? { ...prev, tts_status: st } : prev))}
        />

        {settings.tts.provider === 'local_qwen' ? (
          <div className="grid-3">
            <div className="field">
              <label>语速倍率（{settings.tts.qwen_speed.toFixed(2)}x）</label>
              <input
                type="range"
                min={0.8}
                max={1.35}
                step={0.05}
                value={settings.tts.qwen_speed}
                onChange={(e) => patch((s) => { s.tts.qwen_speed = Number(e.target.value) })}
              />
            </div>
            <div className="field">
              <label>推理设备（防显存冲突）</label>
              <select
                value={settings.tts.qwen_device}
                onChange={(e) =>
                  patch((s) => {
                    s.tts.qwen_device = e.target.value as 'auto' | 'cuda' | 'cpu'
                  })
                }
              >
                <option value="auto">auto（推荐 · 空余显存 ≥3GB 自动用 GPU）</option>
                <option value="cuda">强制 GPU（CUDA）</option>
                <option value="cpu">仅 CPU（完全不占显存）</option>
              </select>
            </div>
            <div className="field">
              <label>目标语言</label>
              <select
                value={settings.tts.qwen_language}
                onChange={(e) => patch((s) => { s.tts.qwen_language = e.target.value })}
              >
                <option value="Chinese">Chinese（中英混排科普推荐）</option>
                <option value="Auto">Auto（自动检测）</option>
                <option value="Japanese">Japanese（日语科普）</option>
                <option value="English">English（英文科普）</option>
              </select>
            </div>
          </div>
        ) : settings.tts.provider === 'edge' ? (
          <div className="grid-2">
            <div className="field">
              <label>Edge-TTS 语速微调</label>
              <input
                type="text"
                value={settings.tts.edge_rate}
                onChange={(e) => patch((s) => { s.tts.edge_rate = e.target.value })}
              />
            </div>
            <div className="field">
              <label>当前选中音色 ID</label>
              <input type="text" value={settings.tts.edge_voice} readOnly />
            </div>
          </div>
        ) : (
          <div className="grid-3">
            <div className="field">
              <label>OpenAI TTS 模型</label>
              <input
                type="text"
                value={settings.tts.openai_model}
                onChange={(e) => patch((s) => { s.tts.openai_model = e.target.value })}
              />
            </div>
            <div className="field">
              <label>OpenAI Base URL</label>
              <input
                type="url"
                value={settings.tts.openai_base_url}
                onChange={(e) => patch((s) => { s.tts.openai_base_url = e.target.value })}
              />
            </div>
            <div className="field">
              <label>OpenAI API Key {settings.tts.has_openai_api_key && <span className="pill emerald">已保存</span>}</label>
              <input
                type="password"
                placeholder="留空沿用已有密钥"
                value={settings.tts.openai_api_key}
                onChange={(e) => patch((s) => { s.tts.openai_api_key = e.target.value })}
              />
            </div>
          </div>
        )}

        <div className="grid-3">
          <div className="field">
            <label>默认视频画幅</label>
            <select
              value={settings.default_aspect}
              onChange={(e) => patch((s) => { s.default_aspect = e.target.value as VideoAspect })}
            >
              <option value="16:9">16:9 横屏（B站 / 公众号视频号）</option>
              <option value="9:16">9:16 竖屏（抖音 / 小红书）</option>
            </select>
          </div>
          <div className="field">
            <label>品牌水印角标</label>
            <input
              type="text"
              value={settings.brand_name}
              onChange={(e) => patch((s) => { s.brand_name = e.target.value })}
            />
          </div>
          <div className="field">
            <label>作者署名</label>
            <input
              type="text"
              value={settings.author_name}
              onChange={(e) => patch((s) => { s.author_name = e.target.value })}
            />
          </div>
        </div>
      </section>

      <section className="card">
        <div className="between">
          <h2>
            <Cpu size={18} />
            2. 课程规划与硬核拆解大模型
          </h2>
          <div className="row">
            <button className="btn small" disabled={loadingModels} onClick={() => void fetchModels()}>
              <RefreshCw size={14} />
              {loadingModels ? '拉取中…' : '拉取可用模型列表'}
            </button>
            <button className="btn small emerald" disabled={testing} onClick={() => void testConnection()}>
              <CheckCircle2 size={14} />
              {testing ? '测试中…' : '测试连通性'}
            </button>
          </div>
        </div>

        <div className="tabs">
          {(['deepseek', 'openai', 'custom'] as const).map((p) => (
            <button
              key={p}
              className={'tab ' + (settings.text_llm.provider === p ? 'active' : '')}
              onClick={() => applyProvider(p)}
            >
              {presets.text_providers[p].label}
            </button>
          ))}
        </div>

        <div className="grid-2">
          <div className="field">
            <label>API Base URL</label>
            <input
              type="url"
              value={settings.text_llm.base_url}
              onChange={(e) => patch((s) => { s.text_llm.base_url = e.target.value })}
            />
          </div>
          <div className="field">
            <label>
              API Key{' '}
              {settings.text_llm.has_api_key && (
                <span className="pill emerald">已保存：{settings.text_llm.api_key_masked}</span>
              )}
            </label>
            <input
              type="password"
              placeholder={settings.text_llm.has_api_key ? '留空继续使用已保存密钥' : '粘贴 sk-... API Key'}
              value={settings.text_llm.api_key}
              onChange={(e) => patch((s) => { s.text_llm.api_key = e.target.value })}
            />
          </div>
        </div>

        <div className="grid-3">
          <div className="field">
            <label>选择模型</label>
            <select
              value={settings.text_llm.model}
              onChange={(e) => patch((s) => { s.text_llm.model = e.target.value })}
            >
              {modelChoices.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>手动填写模型 ID</label>
            <input
              type="text"
              value={settings.text_llm.model}
              onChange={(e) => patch((s) => { s.text_llm.model = e.target.value })}
            />
          </div>
          <div className="field">
            <label>推理强度（reasoning_effort）</label>
            <select
              value={settings.text_llm.reasoning_effort}
              onChange={(e) =>
                patch((s) => {
                  s.text_llm.reasoning_effort = e.target.value as '' | 'low' | 'medium' | 'high'
                })
              }
            >
              <option value="">默认 / 不传</option>
              <option value="low">low（快速）</option>
              <option value="medium">medium（推荐均衡）</option>
              <option value="high">high（深度严谨）</option>
            </select>
          </div>
        </div>

        <div className="grid-2">
          <div className="field">
            <label>最大输出 Token（含推理）</label>
            <input
              type="number"
              min={1024}
              max={32768}
              value={settings.text_llm.max_tokens}
              onChange={(e) => patch((s) => { s.text_llm.max_tokens = Number(e.target.value) || 8192 })}
            />
          </div>
          <div className="field">
            <label>JSON 严格输出模式</label>
            <select
              value={settings.text_llm.json_mode ? 'on' : 'off'}
              onChange={(e) => patch((s) => { s.text_llm.json_mode = e.target.value === 'on' })}
            >
              <option value="on">开启（推荐）</option>
              <option value="off">关闭（部分中转兼容）</option>
            </select>
          </div>
        </div>
      </section>
    </>
  )
}
