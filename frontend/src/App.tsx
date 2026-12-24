import { useCallback, useEffect, useState } from 'react'
import { Clapperboard, Cpu, Layers, SlidersHorizontal } from 'lucide-react'
import { api, type EpisodeItem, type Overview, type SeriesItem } from './api'
import Series from './pages/Series'
import Studio from './pages/Studio'
import Works from './pages/Works'
import Settings from './pages/Settings'

type PageId = 'series' | 'studio' | 'works' | 'settings'

export default function App() {
  const [page, setPage] = useState<PageId>('series')
  const [overview, setOverview] = useState<Overview>()
  const [picked, setPicked] = useState<{ series: SeriesItem; episode: EpisodeItem } | null>(null)
  const [activeProjectId, setActiveProjectId] = useState('')
  const [notice, setNotice] = useState<{ message: string; kind: 'success' | 'error' } | null>(null)

  const refreshOverview = useCallback(async () => {
    try {
      setOverview(await api<Overview>('/api/overview'))
    } catch {
      // handled inside pages
    }
  }, [])

  useEffect(() => {
    void refreshOverview()
    let timer = 0
    const handler = (evt: Event) => {
      const detail = (evt as CustomEvent<{ message: string; kind: 'success' | 'error' }>).detail
      setNotice(detail)
      window.clearTimeout(timer)
      timer = window.setTimeout(() => setNotice(null), detail.kind === 'error' ? 5000 : 2800)
    }
    window.addEventListener('kf-toast', handler)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('kf-toast', handler)
    }
  }, [refreshOverview])

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div>
            <div className="brand-title">DeepCraft 工坊</div>
            <div className="brand-sub">硬核 AI 合集 · 动画 + 图解双出</div>
          </div>
        </div>

        <nav className="nav">
          <button className={page === 'series' ? 'active' : ''} onClick={() => setPage('series')}>
            <Layers size={17} />
            连载合集大纲
            {overview && (
              <span className="nav-badge">
                {overview.episode_done}/{overview.episode_total}
              </span>
            )}
          </button>
          <button className={page === 'studio' ? 'active' : ''} onClick={() => setPage('studio')}>
            <Cpu size={17} />
            单集制作台
          </button>
          <button className={page === 'works' ? 'active' : ''} onClick={() => setPage('works')}>
            <Clapperboard size={17} />
            成品对比室
            {overview && <span className="nav-badge">{overview.project_total}</span>}
          </button>
          <button className={page === 'settings' ? 'active' : ''} onClick={() => setPage('settings')}>
            <SlidersHorizontal size={17} />
            模型与 API 配置
          </button>
        </nav>

        {overview && (
          <div className="side-status">
            <strong>
              <i className={overview.has_text_key ? 'dot-live' : 'dot-warn'} />
              {overview.has_text_key ? '大模型在线' : '请先配 API Key'}
            </strong>
            <div>模型：{overview.text_model}</div>
            <div>画幅：默认 {overview.default_aspect}</div>
            <div>
              配音：
              {overview.tts_provider === 'local_qwen'
                ? `本地 Qwen3 · ${overview.tts_voice}`
                : overview.tts_provider === 'edge'
                  ? `Edge · ${overview.tts_voice}`
                  : `OpenAI · ${overview.tts_voice}`}
            </div>
          </div>
        )}
      </aside>

      <main className="main">
        {page === 'series' && (
          <Series
            onChanged={refreshOverview}
            onProduceEpisode={(series, episode) => {
              setPicked({ series, episode })
              setPage('studio')
            }}
            onViewProject={(pid) => {
              setActiveProjectId(pid)
              setPage('works')
            }}
          />
        )}
        {page === 'studio' && (
          <Studio
            overview={overview}
            picked={picked}
            onClearPicked={() => setPicked(null)}
            onBackToSeries={() => setPage('series')}
            onOpenSettings={() => setPage('settings')}
            onVoiceChanged={refreshOverview}
            onFinished={(pid) => {
              void refreshOverview()
              setActiveProjectId(pid)
              setPage('works')
            }}
          />
        )}
        {page === 'works' && (
          <Works initialProjectId={activeProjectId} onChanged={refreshOverview} />
        )}
        {page === 'settings' && <Settings onSaved={refreshOverview} />}
      </main>

      {notice && <div className={'toast ' + notice.kind}>{notice.message}</div>}
    </div>
  )
}
