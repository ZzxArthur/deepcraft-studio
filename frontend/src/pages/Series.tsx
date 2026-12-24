import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, Eye, Layers, Play, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api, toast, type EpisodeItem, type SeriesDomain, type SeriesItem } from '../api'

const DOMAINS: SeriesDomain[] = ['强化学习', '深度学习', '大模型与Agent', 'AI前沿']

export default function Series({
  onChanged,
  onProduceEpisode,
  onViewProject,
}: {
  onChanged: () => void
  onProduceEpisode: (series: SeriesItem, episode: EpisodeItem) => void
  onViewProject: (projectId: string) => void
}) {
  const [list, setList] = useState<SeriesItem[]>([])
  const [activeId, setActiveId] = useState('')
  const [showPlan, setShowPlan] = useState(false)
  const [planTopic, setPlanTopic] = useState('')
  const [planDomain, setPlanDomain] = useState<SeriesDomain>('强化学习')
  const [planCount, setPlanCount] = useState(10)
  const [planning, setPlanning] = useState(false)

  const [showAddEp, setShowAddEp] = useState(false)
  const [epTitle, setEpTitle] = useState('')
  const [epConcept, setEpConcept] = useState('')
  const [epAnalogy, setEpAnalogy] = useState('')
  const [epFormula, setEpFormula] = useState('')

  const load = useCallback(async () => {
    const res = await api<SeriesItem[]>('/api/series')
    setList(res)
    if (!activeId && res.length) setActiveId(res[0].id)
    else if (activeId && !res.some((s) => s.id === activeId)) setActiveId(res[0]?.id || '')
  }, [activeId])

  useEffect(() => {
    void load().catch((e) => toast((e as Error).message, 'error'))
  }, [load])

  const current = list.find((s) => s.id === activeId) || list[0]

  async function handlePlanSeries() {
    if (!planTopic.trim()) return
    setPlanning(true)
    try {
      const res = await api<{ series_id: string; title: string; episode_count: number }>('/api/series/plan', {
        method: 'POST',
        body: JSON.stringify({ topic: planTopic.trim(), domain: planDomain, episode_count: planCount }),
      })
      toast(`已生成新合集《${res.title}》（共 ${res.episode_count} 讲）`)
      setShowPlan(false)
      setPlanTopic('')
      await load()
      setActiveId(res.series_id)
      onChanged()
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setPlanning(false)
    }
  }

  async function handleAddEp() {
    if (!current || !epTitle.trim()) return
    const nextNo = (current.episodes.reduce((m, e) => Math.max(m, e.ep_no), 0) || 0) + 1
    try {
      await api(`/api/series/${encodeURIComponent(current.id)}/episodes`, {
        method: 'POST',
        body: JSON.stringify({
          ep_no: nextNo,
          title: epTitle.trim(),
          core_concept: epConcept.trim(),
          intuition_analogy: epAnalogy.trim(),
          key_formula: epFormula.trim(),
        }),
      })
      toast(`已追加第 ${nextNo} 讲`)
      setShowAddEp(false)
      setEpTitle('')
      setEpConcept('')
      setEpAnalogy('')
      setEpFormula('')
      await load()
      onChanged()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  async function removeEp(id: number) {
    try {
      await api(`/api/episodes/${id}`, { method: 'DELETE' })
      toast('已删除该讲')
      await load()
      onChanged()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>连载合集大纲</h1>
          <p>先定体系，再从 EP01 一集集做到底——每集自动继承术语表、上集回顾与下集预告。</p>
        </div>
        <button className="btn primary" onClick={() => setShowPlan(true)}>
          <Sparkles size={16} />
          AI 规划新连载合集
        </button>
      </div>

      <div className="series-cards">
        {list.map((s) => {
          const pct = s.total_eps ? Math.round((s.done_eps / s.total_eps) * 100) : 0
          return (
            <button
              key={s.id}
              className={'series-card ' + (s.id === current?.id ? 'active' : '')}
              onClick={() => setActiveId(s.id)}
            >
              <div className="between">
                <span className="pill blue">{s.domain}</span>
                <span className="pill dark">
                  {s.done_eps}/{s.total_eps} 讲
                </span>
              </div>
              <h3>{s.title}</h3>
              <p>{s.tagline}</p>
              <div className="progress-bar">
                <div className="progress-fill" style={{ width: `${pct}%` }} />
              </div>
            </button>
          )
        })}
      </div>

      {current && (
        <section className="card">
          <div className="between">
            <div>
              <h2>
                <Layers size={18} />
                {current.title}
              </h2>
              <div style={{ fontSize: 13, color: '#64748b', marginTop: 4 }}>
                受众：{current.target_audience} · 共 {current.total_eps} 讲（已完成 {current.done_eps} 讲）
              </div>
            </div>
            <button className="btn small" onClick={() => setShowAddEp(true)}>
              <Plus size={14} />
              追加新的一讲
            </button>
          </div>

          <div className="ep-list">
            {current.episodes.map((ep) => (
              <div key={ep.id} className={'ep-row ' + (ep.status === 'done' ? 'done' : '')}>
                <div className="ep-num">EP{String(ep.ep_no).padStart(2, '0')}</div>
                <div style={{ minWidth: 0 }}>
                  <div className="row" style={{ gap: 8 }}>
                    <strong style={{ fontSize: 15 }}>{ep.title}</strong>
                    {ep.core_concept && <span className="pill blue">{ep.core_concept}</span>}
                    {ep.status === 'done' && (
                      <span className="pill emerald">
                        <CheckCircle2 size={12} /> 已产出
                      </span>
                    )}
                  </div>
                  {ep.intuition_analogy && (
                    <div style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
                      直觉类比：{ep.intuition_analogy}
                    </div>
                  )}
                  {ep.key_formula && <div className="ep-formula">{ep.key_formula}</div>}
                </div>
                <div className="row">
                  {ep.status === 'done' && ep.project_id && (
                    <button className="btn small emerald" onClick={() => onViewProject(ep.project_id)}>
                      <Eye size={14} />
                      看成品
                    </button>
                  )}
                  <button className="btn small primary" onClick={() => onProduceEpisode(current, ep)}>
                    <Play size={14} />
                    {ep.status === 'done' ? '重制本集' : '制作本集'}
                  </button>
                  <button className="btn small danger" onClick={() => void removeEp(ep.id)}>
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {showPlan && (
        <div className="modal-bg" onClick={() => setShowPlan(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <h2>AI 规划新硬核连载合集</h2>
            <div className="field">
              <label>合集主题方向</label>
              <input
                type="text"
                placeholder="例如：10 讲彻底看懂扩散模型与视频生成 / 12 讲讲透计算机视觉多模态"
                value={planTopic}
                onChange={(e) => setPlanTopic(e.target.value)}
              />
            </div>
            <div className="grid-2">
              <div className="field">
                <label>所属领域</label>
                <select value={planDomain} onChange={(e) => setPlanDomain(e.target.value as SeriesDomain)}>
                  {DOMAINS.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>规划集数（3~25 讲）</label>
                <input
                  type="number"
                  min={3}
                  max={25}
                  value={planCount}
                  onChange={(e) => setPlanCount(Number(e.target.value) || 10)}
                />
              </div>
            </div>
            <div className="row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn" onClick={() => setShowPlan(false)}>取消</button>
              <button className="btn primary" disabled={planning} onClick={() => void handlePlanSeries()}>
                {planning ? 'AI 正在排课中…' : '生成整套课程大纲'}
              </button>
            </div>
          </div>
        </div>
      )}

      {showAddEp && current && (
        <div className="modal-bg" onClick={() => setShowAddEp(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <h2>为《{current.title}》追加新的一讲</h2>
            <div className="field">
              <label>本集标题</label>
              <input type="text" value={epTitle} onChange={(e) => setEpTitle(e.target.value)} />
            </div>
            <div className="field">
              <label>核心技术概念</label>
              <input type="text" value={epConcept} onChange={(e) => setEpConcept(e.target.value)} />
            </div>
            <div className="field">
              <label>直觉类比方向</label>
              <input type="text" value={epAnalogy} onChange={(e) => setEpAnalogy(e.target.value)} />
            </div>
            <div className="field">
              <label>核心数学公式（选填）</label>
              <input type="text" value={epFormula} onChange={(e) => setEpFormula(e.target.value)} />
            </div>
            <div className="row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn" onClick={() => setShowAddEp(false)}>取消</button>
              <button className="btn primary" onClick={() => void handleAddEp()}>保存追加</button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
