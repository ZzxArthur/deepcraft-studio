import { useCallback, useEffect, useState } from 'react'
import { Copy, Download, FileText, Film, Layers, RefreshCw, Sliders, Trash2 } from 'lucide-react'
import {
  api,
  copyText,
  copyWechatRichText,
  toast,
  type EpisodeBlueprint,
  type ProjectDetail,
  type ProjectMeta,
  type VideoAspect,
} from '../api'

export default function Works({
  initialProjectId,
  onChanged,
}: {
  initialProjectId?: string
  onChanged: () => void
}) {
  const [projects, setProjects] = useState<ProjectMeta[]>([])
  const [selectedId, setSelectedId] = useState(initialProjectId || '')
  const [detail, setDetail] = useState<ProjectDetail | null>(null)
  const [draftBp, setDraftBp] = useState<EpisodeBlueprint | null>(null)
  const [tab, setTab] = useState<'dual' | 'scenes' | 'article'>('dual')
  const [lightbox, setLightbox] = useState('')
  const [busy, setBusy] = useState('')

  const loadList = useCallback(async () => {
    const list = await api<ProjectMeta[]>('/api/projects')
    setProjects(list)
    if (!selectedId && list.length) setSelectedId(list[0].id)
    else if (selectedId && !list.some((p) => p.id === selectedId)) setSelectedId(list[0]?.id || '')
  }, [selectedId])

  useEffect(() => {
    if (initialProjectId) setSelectedId(initialProjectId)
  }, [initialProjectId])

  useEffect(() => {
    void loadList().catch((e) => toast((e as Error).message, 'error'))
  }, [loadList])

  useEffect(() => {
    if (!selectedId) {
      setDetail(null)
      setDraftBp(null)
      return
    }
    void api<ProjectDetail>(`/api/projects/${encodeURIComponent(selectedId)}`)
      .then((d) => {
        setDetail(d)
        setDraftBp(structuredClone(d.blueprint))
      })
      .catch((e) => toast((e as Error).message, 'error'))
  }, [selectedId])

  async function rerender(opts: { aspect: VideoAspect; rebuild_cards: boolean; rebuild_video: boolean }) {
    if (!detail || !draftBp) return
    setBusy(opts.rebuild_video ? `正在重新渲染 ${opts.aspect} 逐帧动画视频…` : '正在重绘科技图解卡片…')
    try {
      const updated = await api<ProjectDetail>(`/api/projects/${encodeURIComponent(detail.meta.id)}`, {
        method: 'PUT',
        body: JSON.stringify({ blueprint: draftBp, ...opts }),
      })
      setDetail(updated)
      setDraftBp(structuredClone(updated.blueprint))
      await loadList()
      onChanged()
      toast('成品已重新渲染更新！')
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy('')
    }
  }

  async function handleDelete(id: string) {
    try {
      await api(`/api/projects/${encodeURIComponent(id)}`, { method: 'DELETE' })
      toast('已删除该期成品')
      if (selectedId === id) setSelectedId('')
      await loadList()
      onChanged()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  function updateScene(idx: number, patch: Record<string, unknown>) {
    if (!draftBp) return
    const next = structuredClone(draftBp)
    next.scenes[idx] = { ...next.scenes[idx], ...patch }
    setDraftBp(next)
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>成品对比室</h1>
          <p>3Blue1Brown 逐帧算法动画视频 + Jay Alammar 科技图解系列卡片 + 公众号/知乎深度长文，一站审改打包。</p>
        </div>
        {detail?.meta.zip_url && (
          <a className="btn primary" href={detail.meta.zip_url} download>
            <Download size={16} />
            打包下载本集全套 ZIP（视频 + 卡片 + 字幕 + 长文）
          </a>
        )}
      </div>

      {!projects.length ? (
        <div className="card empty">还没有已完成的单集，去「连载合集大纲」选一集点「制作本集」开始吧！</div>
      ) : (
        <div className="works-layout">
          <div className="work-list">
            {projects.map((p) => (
              <div
                key={p.id}
                className={'work-item ' + (p.id === selectedId ? 'active' : '')}
                onClick={() => setSelectedId(p.id)}
              >
                <div className="between">
                  <span className="pill dark">
                    EP{String(p.ep_no).padStart(2, '0')}/{p.total_eps}
                  </span>
                  <button
                    className="btn small danger"
                    style={{ padding: '3px 6px' }}
                    onClick={(e) => {
                      e.stopPropagation()
                      void handleDelete(p.id)
                    }}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
                <strong>{p.title}</strong>
                <div style={{ fontSize: 12, color: '#64748b' }}>{p.series_title}</div>
                <div className="row" style={{ gap: 6 }}>
                  {p.has_video && (
                    <span className="pill emerald">
                      {p.aspect} · {Math.round(p.video_duration)}s
                    </span>
                  )}
                  {p.has_cards && <span className="pill blue">{p.card_count} 图解卡</span>}
                </div>
              </div>
            ))}
          </div>

          {detail && draftBp && (
            <div style={{ display: 'grid', gap: 16 }}>
              <div className="card">
                <div className="between">
                  <div>
                    <div className="row" style={{ gap: 8, marginBottom: 6 }}>
                      <span className="pill dark">
                        EP{String(detail.blueprint.ep_no).padStart(2, '0')} / {detail.blueprint.total_eps}
                      </span>
                      <span className="pill blue">{detail.blueprint.series_title}</span>
                    </div>
                    <h2 style={{ fontSize: 19 }}>{detail.blueprint.title}</h2>
                    {detail.blueprint.key_formula && (
                      <div className="ep-formula">{detail.blueprint.key_formula}</div>
                    )}
                  </div>
                  <div className="tabs">
                    <button className={'tab ' + (tab === 'dual' ? 'active' : '')} onClick={() => setTab('dual')}>
                      <Layers size={14} style={{ marginRight: 5, verticalAlign: -2 }} />
                      动画视频 + 科技图解
                    </button>
                    <button className={'tab ' + (tab === 'scenes' ? 'active' : '')} onClick={() => setTab('scenes')}>
                      <Sliders size={14} style={{ marginRight: 5, verticalAlign: -2 }} />
                      逐幕编辑 & 重渲染
                    </button>
                    <button className={'tab ' + (tab === 'article' ? 'active' : '')} onClick={() => setTab('article')}>
                      <FileText size={14} style={{ marginRight: 5, verticalAlign: -2 }} />
                      公众号 / 知乎长文
                    </button>
                  </div>
                </div>
              </div>

              {tab === 'dual' && (
                <>
                  {/* 1. 3Blue1Brown 算法动画视频播放影院 */}
                  <section className="video-theater">
                    <div className="between" style={{ color: '#e2e8f0' }}>
                      <div className="row" style={{ gap: 8 }}>
                        <Film size={16} color="#38bdf8" />
                        <strong style={{ fontSize: 14 }}>
                          3Blue1Brown 逐帧算法动画视频（{detail.meta.aspect} · {detail.meta.video_duration.toFixed(1)}s）
                        </strong>
                      </div>
                      <div className="row">
                        <button
                          className="btn small"
                          disabled={Boolean(busy)}
                          onClick={() =>
                            void rerender({
                              aspect: detail.meta.aspect,
                              rebuild_cards: false,
                              rebuild_video: true,
                            })
                          }
                        >
                          <RefreshCw size={13} />
                          {busy || '用当前音色重配视频'}
                        </button>
                        <button
                          className="btn small"
                          disabled={Boolean(busy)}
                          onClick={() =>
                            void rerender({
                              aspect: detail.meta.aspect === '16:9' ? '9:16' : '16:9',
                              rebuild_cards: false,
                              rebuild_video: true,
                            })
                          }
                        >
                          <RefreshCw size={13} />
                          {`转制 ${detail.meta.aspect === '16:9' ? '9:16 竖屏' : '16:9 横屏'}版`}
                        </button>
                        {detail.meta.video_url && (
                          <a
                            className="btn small primary"
                            href={detail.meta.video_url}
                            download={`EP${String(detail.blueprint.ep_no).padStart(2, '0')}_${detail.blueprint.core_concept}.mp4`}
                          >
                            <Download size={13} />
                            下载 MP4
                          </a>
                        )}
                      </div>
                    </div>
                    {detail.meta.video_url ? (
                      <video
                        key={detail.meta.video_url}
                        className={detail.meta.aspect === '16:9' ? 'wide' : 'tall'}
                        src={detail.meta.video_url}
                        controls
                        preload="metadata"
                        playsInline
                      />
                    ) : (
                      <div className="empty" style={{ color: '#94a3b8' }}>本期尚未生成动画视频</div>
                    )}
                  </section>

                  {/* 2. Jay Alammar 科技图解系列卡片 */}
                  <section className="card">
                    <div className="between">
                      <h2>Jay Alammar 极简科技图解卡片（{detail.meta.cards.length} 页 · 3:4）</h2>
                      <span className="pill blue">点击任意卡片查看大图与下载</span>
                    </div>
                    <div className="card-gallery">
                      {detail.meta.cards.map((url, i) => (
                        <div key={url} className="card-tile" onClick={() => setLightbox(url)}>
                          <span className="card-num">P{i + 1}</span>
                          <img src={url} alt={`图解卡片 ${i + 1}`} loading="lazy" />
                        </div>
                      ))}
                    </div>
                  </section>

                  {/* 3. B站 + 小红书发布文案 */}
                  <div className="grid-2">
                    <section className="card">
                      <div className="between">
                        <h2>B站 / 视频号发布信息</h2>
                        <button
                          className="btn small primary"
                          onClick={() =>
                            void copyText(
                              `${detail.blueprint.social.bilibili_title}\n\n${detail.blueprint.social.bilibili_desc}`,
                              'B站标题与简介',
                            )
                          }
                        >
                          <Copy size={13} />
                          复制全部
                        </button>
                      </div>
                      <div style={{ fontWeight: 700, fontSize: 15 }}>{detail.blueprint.social.bilibili_title}</div>
                      <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 13.5, color: '#334155' }}>
                        {detail.blueprint.social.bilibili_desc}
                      </pre>
                    </section>

                    <section className="card">
                      <div className="between">
                        <h2>小红书图文发布文案</h2>
                        <button
                          className="btn small primary"
                          onClick={() =>
                            void copyText(
                              `${detail.blueprint.social.xhs_titles[0]}\n\n${detail.blueprint.social.xhs_body}\n\n${detail.blueprint.social.hashtags.join(' ')}`,
                              '小红书文案',
                            )
                          }
                        >
                          <Copy size={13} />
                          复制正文+话题
                        </button>
                      </div>
                      <div style={{ display: 'grid', gap: 6 }}>
                        {detail.blueprint.social.xhs_titles.map((t, i) => (
                          <div key={i} className="between" style={{ fontSize: 13.5, fontWeight: 700 }}>
                            <span>{i + 1}. {t}</span>
                            <button className="btn small" onClick={() => void copyText(t, '标题')}>复制</button>
                          </div>
                        ))}
                      </div>
                      <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 13.5, color: '#334155' }}>
                        {detail.blueprint.social.xhs_body}
                      </pre>
                      <div className="row">
                        {detail.blueprint.social.hashtags.map((tag) => (
                          <span key={tag} className="pill emerald">{tag}</span>
                        ))}
                      </div>
                      <div style={{ fontSize: 13, color: '#475569', borderTop: '1px dashed #dbe4ef', paddingTop: 10 }}>
                        <strong>推荐置顶评论：</strong>{detail.blueprint.social.pinned_comment}
                      </div>
                    </section>
                  </div>
                </>
              )}

              {tab === 'scenes' && (
                <section className="card">
                  <div className="between">
                    <h2>逐幕修改标题、公式与口播台词（局部重渲染，不重调大模型）</h2>
                    <div className="row">
                      <button
                        className="btn small"
                        disabled={Boolean(busy)}
                        onClick={() =>
                          void rerender({
                            aspect: detail.meta.aspect,
                            rebuild_cards: true,
                            rebuild_video: false,
                          })
                        }
                      >
                        {busy || '仅重绘 7 张科技图解卡'}
                      </button>
                      <button
                        className="btn small primary"
                        disabled={Boolean(busy)}
                        onClick={() =>
                          void rerender({
                            aspect: detail.meta.aspect,
                            rebuild_cards: true,
                            rebuild_video: true,
                          })
                        }
                      >
                        {busy || `重绘卡片 + 重新渲染 ${detail.meta.aspect} 动画`}
                      </button>
                    </div>
                  </div>
                  <div style={{ display: 'grid', gap: 12 }}>
                    {draftBp.scenes.map((sc, idx) => (
                      <div key={sc.step_no} className="scene-box">
                        <div className="between">
                          <strong>第 {sc.step_no} 幕 · {sc.visual_type}</strong>
                          <span className="pill blue">{sc.subtitle_badge || sc.role}</span>
                        </div>
                        <div className="grid-2">
                          <div className="field">
                            <label>本幕标题</label>
                            <input
                              type="text"
                              value={sc.heading}
                              onChange={(e) => updateScene(idx, { heading: e.target.value })}
                            />
                          </div>
                          <div className="field">
                            <label>核心公式（可选）</label>
                            <input
                              type="text"
                              value={sc.formula_expr}
                              onChange={(e) => updateScene(idx, { formula_expr: e.target.value })}
                            />
                          </div>
                        </div>
                        <div className="field">
                          <label>底部核心要点</label>
                          <input
                            type="text"
                            value={sc.takeaway}
                            onChange={(e) => updateScene(idx, { takeaway: e.target.value })}
                          />
                        </div>
                        <div className="field">
                          <label>视频解说口播（决定配音与字幕）</label>
                          <textarea
                            style={{ minHeight: 58 }}
                            value={sc.narration}
                            onChange={(e) => updateScene(idx, { narration: e.target.value })}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {tab === 'article' && (
                <section className="card">
                  <div className="between">
                    <div>
                      <h2>{detail.blueprint.article.title}</h2>
                      <div style={{ fontSize: 13, color: '#64748b', marginTop: 4 }}>
                        摘要：{detail.blueprint.article.summary}
                      </div>
                    </div>
                    <div className="row">
                      <button className="btn small" onClick={() => void copyText(detail.article_md, 'Markdown 长文')}>
                        复制 Markdown（知乎推荐）
                      </button>
                      <button
                        className="btn small primary"
                        onClick={() => void copyWechatRichText(detail.wechat_html, detail.article_md)}
                      >
                        <Copy size={14} />
                        一键复制公众号富文本
                      </button>
                    </div>
                  </div>
                  <div
                    style={{ padding: 20, border: '1px solid #dbe4ef', borderRadius: 12, background: '#fff' }}
                    dangerouslySetInnerHTML={{ __html: detail.wechat_html }}
                  />
                </section>
              )}
            </div>
          )}
        </div>
      )}

      {lightbox && (
        <div className="modal-bg" onClick={() => setLightbox('')}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 640 }}>
            <img className="modal-img" src={lightbox} alt="科技图解大图" />
            <div className="between">
              <a className="btn primary small" href={lightbox} download>
                <Download size={14} />
                下载此张高清 PNG
              </a>
              <button className="btn small" onClick={() => setLightbox('')}>关闭</button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
