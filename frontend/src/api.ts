export type SeriesDomain = '强化学习' | '深度学习' | '大模型与Agent' | 'AI前沿'
export type VideoAspect = '16:9' | '9:16'

export type EpisodeItem = {
  id: number
  series_id: string
  ep_no: number
  title: string
  core_concept: string
  intuition_analogy: string
  key_formula: string
  prerequisites: string
  status: 'planned' | 'done'
  project_id: string
}

export type SeriesItem = {
  id: string
  title: string
  domain: SeriesDomain
  tagline: string
  target_audience: string
  terminology: Record<string, string>
  total_eps: number
  done_eps: number
  episodes: EpisodeItem[]
}

export type FormulaTerm = {
  symbol: string
  color: 'blue' | 'amber' | 'emerald' | 'rose' | 'purple'
  meaning: string
}

export type EpisodeScene = {
  step_no: number
  role: string
  visual_type: string
  heading: string
  subtitle_badge: string
  takeaway: string
  formula_expr: string
  formula_terms: FormulaTerm[]
  visual_data: Record<string, unknown>
  narration: string
}

export type EpisodeBlueprint = {
  series_title: string
  ep_no: number
  total_eps: number
  title: string
  core_concept: string
  domain: SeriesDomain
  recap_prev: string
  next_teaser: string
  intuition_analogy: string
  key_formula: string
  scenes: EpisodeScene[]
  social: {
    bilibili_title: string
    bilibili_desc: string
    xhs_titles: string[]
    xhs_body: string
    hashtags: string[]
    pinned_comment: string
  }
  article: {
    title: string
    summary: string
    lead: string
    sections: Array<{ heading: string; body: string }>
    closing_teaser: string
  }
}

export type ProjectMeta = {
  id: string
  series_id: string
  series_title: string
  episode_id: number | null
  ep_no: number
  total_eps: number
  title: string
  core_concept: string
  domain: string
  intuition_analogy: string
  aspect: VideoAspect
  card_count: number
  has_cards: boolean
  has_video: boolean
  video_duration: number
  mock: boolean
  created_at: string
  updated_at: string
  cards: string[]
  video_url: string
  zip_url: string
}

export type ProjectDetail = {
  meta: ProjectMeta
  blueprint: EpisodeBlueprint
  article_md: string
  wechat_html: string
}

export type TTSProvider = 'local_qwen' | 'edge' | 'openai'

export type VoiceProfile = {
  id: string
  name: string
  tag: string
  lang: string
  desc: string
  label?: string
}

export type LocalTTSStatus = {
  installed: boolean
  model_ready: boolean
  model_dir: string
  loaded: boolean
  loaded_device: string
  cuda_available: boolean
  gpu_name: string
  vram_free_gb: number
  license: string
}

export type Overview = {
  brand_name: string
  default_aspect: VideoAspect
  series_total: number
  episode_total: number
  episode_done: number
  project_total: number
  text_provider: string
  text_model: string
  has_text_key: boolean
  tts_provider: TTSProvider
  tts_voice: string
  tts_voice_label: string
}

export type JobState = {
  id: string
  status: 'running' | 'success' | 'failed'
  stage: string
  logs: string[]
  project_id: string | null
  error: string
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (typeof init.body === 'string') {
    init.headers = { 'Content-Type': 'application/json', ...init.headers }
  }
  const res = await fetch(path, init).catch(() => {
    throw new Error('无法连接本地服务，请确认 kfactory serve 正在运行（端口 8100）。')
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : '请求失败，请检查配置或重试。')
  }
  return data as T
}

export function toast(message: string, kind: 'success' | 'error' = 'success') {
  window.dispatchEvent(new CustomEvent('kf-toast', { detail: { message, kind } }))
}

export async function copyText(text: string, label = '文案') {
  try {
    await navigator.clipboard.writeText(text)
    toast(`${label}已复制到剪贴板`)
  } catch {
    toast('剪贴板不可用，请手动复制', 'error')
  }
}

export async function copyWechatRichText(html: string, plain: string) {
  try {
    if (typeof ClipboardItem !== 'undefined' && navigator.clipboard.write) {
      const item = new ClipboardItem({
        'text/html': new Blob([html], { type: 'text/html' }),
        'text/plain': new Blob([plain], { type: 'text/plain' }),
      })
      await navigator.clipboard.write([item])
      toast('公众号/知乎富文本已复制，可直接粘贴保留排版')
      return
    }
    await navigator.clipboard.writeText(plain)
    toast('已复制纯文本')
  } catch {
    toast('复制失败，请允许页面访问剪贴板', 'error')
  }
}
