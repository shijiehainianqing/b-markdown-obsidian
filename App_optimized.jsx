import { useCallback, useMemo, useState } from 'react'
import './index.css'

// 自动检测 API 地址
const API = (() => {
  if (typeof window !== 'undefined') {
    const { protocol, hostname } = window.location
    // 如果是从前端服务器访问，使用相同主机
    return `${protocol}//${hostname}:8000`
  }
  return 'http://127.0.0.1:8000'
})()

const PLATFORM_PRESETS = {
  bilibili: {
    label: 'B站',
    group: '视频',
    login: false,
    url: 'https://search.bilibili.com/all?keyword={keyword}',
    fetcher: 'stealthy',
    selector: '.bili-video-card__wrap',
    fields: {
      title: '.bili-video-card__info--tit::text',
      bv: 'a@href',
      duration: '.bili-video-card__stats__duration::text',
      views: '.bili-video-card__stats--item span::text',
      cover: '.bili-video-card__cover picture img@src',
    },
  },
  xvideos: {
    label: 'XVIDEOS',
    group: '视频',
    login: false,
    url: 'https://www.xvideos.com/?k={keyword}',
    fetcher: 'stealthy',
    selector: '.thumb-block',
    fields: {
      title: 'p.title a@title',
      link: 'a@href',
      duration: '.duration',
      cover: '.thumb img@src',
    },
  },
  youtube: {
    label: 'YouTube',
    group: '视频',
    login: true,
    url: 'https://www.youtube.com/results?search_query={keyword}',
    fetcher: 'stealthy',
    selector: 'body',
    fields: {
      title: 'title',
      link: 'link',
      duration: 'duration',
      channel: 'channel',
      views: 'views',
      cover: 'cover',
    },
  },
  pornhub: {
    label: 'Pornhub',
    group: '视频',
    login: false,
    url: 'https://www.pornhub.com/video/search?search={keyword}',
    fetcher: 'stealthy',
    selector: '.pcVideoListItem',
    fields: {
      title: '.title a@title',
      link: '.phimage a@href',
      duration: '.duration',
      views: '.views var',
      cover: '.phimage img@src',
    },
  },
  douyin: {
    label: '抖音',
    group: '短视频',
    login: true,
    url: 'https://www.douyin.com/search/{keyword}?type=general',
    fetcher: 'dynamic',
    selector: '.search-result-card',
    fields: {
      title: '.BjLsdJMi',
      link: '~waterfall_item_(\\d+)~',
      duration: '.FnM1bbIQ',
      likes: '.pMq55q1M span',
      author: '.WldPmwm5',
      cover: 'img@src',
    },
  },
  taobao: {
    label: '淘宝',
    group: '电商',
    login: true,
    url: 'https://s.taobao.com/search?q={keyword}',
    fetcher: 'stealthy',
    selector: '[class*="doubleCardWrapper"]',
    fields: {
      title: '[class*="title--"]:not([class*="shop"]) span::text',
      price: '[class*="priceInt"]::text',
      sales: '[class*="realSales"]::text',
      link: 'a@href',
      shop: '[class*="shopName"]::text',
      cover: 'img@src',
    },
  },
  xianyu: {
    label: '闲鱼',
    group: '电商',
    login: true,
    url: 'https://www.goofish.com/search?q={keyword}',
    fetcher: 'stealthy',
    selector: '[class*="feeds-item-wrap--"]',
    fields: {
      title: '[class*="main-title--"]::text',
      price: '[class*="number--"]::text',
      link: 'a@href',
      seller: '[class*="seller-text--"]::text',
      location: '[class*="seller-text-wrap--"]@title',
      cover: '[class*="feeds-image--"]@src',
    },
  },
  zhihu: {
    label: '知乎',
    group: '内容',
    login: true,
    url: 'https://www.zhihu.com/search?type=content&q={keyword}',
    fetcher: 'stealthy',
    selector: '.List-item',
    fields: {
      title: '.ContentItem-title a::text',
      link: '.ContentItem-title a@href',
      excerpt: '.RichText::text',
      votes: 'button[aria-label*="赞同"]::text',
      comments: '[class*="ContentItem-action"]:last-child span::text',
      author: '[class*="AuthorInfo"] [class*="name"]::text',
      cover: '[class*="RichContent-cover"] img@src',
    },
  },
  twitter: {
    label: 'Twitter / X',
    group: '社交',
    login: true,
    url: 'https://x.com/search?q={keyword}&src=typed_query&f=top',
    fetcher: 'stealthy',
    selector: 'article[data-testid="tweet"]',
    fields: {
      text: '[data-testid="tweetText"]::text',
      user: '[data-testid="User-Name"] a::text',
      link: 'a[href*="/status/"]@href',
      time: 'time@datetime',
      replies: '[data-testid="reply"]::text',
      retweets: '[data-testid="retweet"]::text',
      likes: '[data-testid="like"]::text',
      views: '[aria-label*="查看"] span::text',
      cover: '[data-testid="tweetPhoto"] img@src',
    },
  },
}

const DEFAULT_KEYWORD = ''

function makeUrl(template, keyword) {
  return template.replace('{keyword}', encodeURIComponent(keyword.trim()))
}

function isUrl(value) {
  return typeof value === 'string' && /^https?:\/\//i.test(value.trim())
}

function looksLikeImage(value, field) {
  if (field === 'cover') return true
  return typeof value === 'string' && /^https?:\/\/.+\.(jpg|jpeg|png|gif|webp|avif|svg)(\?.*)?$/i.test(value.trim())
}

function firstUsefulError(payload, fallback) {
  if (!payload) return fallback
  if (typeof payload.detail === 'string') return payload.detail
  if (typeof payload.error === 'string') return payload.error
  return fallback
}

// CSV 导出工具
function escapeCsvValue(value) {
  if (value === null || value === undefined) return ''
  const str = String(value)
  if (str.includes('"') || str.includes(',') || str.includes('\n') || str.includes('\r')) {
    return `"${str.replace(/"/g, '""')}"`
  }
  return str
}

function exportToCsv(results, platform) {
  if (!results?.success || !results.data?.length) return

  const { fields, data } = results
  const BOM = '\uFEFF' // Excel 需要 BOM 才能正确显示中文
  const header = fields.map(escapeCsvValue).join(',')
  const rows = data.map(row =>
    fields.map(field => escapeCsvValue(row[field] || '')).join(',')
  )
  const csv = BOM + [header, ...rows].join('\n')

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const timestamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')
  link.href = url
  link.download = `scrapling_${platform}_${timestamp}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function exportToJson(results, platform) {
  if (!results?.success || !results.data?.length) return

  const json = JSON.stringify(results.data, null, 2)
  const blob = new Blob([json], { type: 'application/json;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const timestamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')
  link.href = url
  link.download = `scrapling_${platform}_${timestamp}.json`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

export default function App() {
  const [keyword, setKeyword] = useState(DEFAULT_KEYWORD)
  const [selected, setSelected] = useState({ bilibili: true, youtube: true, douyin: true })
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState({})
  const [activeTab, setActiveTab] = useState('bilibili')
  const [notice, setNotice] = useState('')
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [parallelMode, setParallelMode] = useState(true)
  const [completedCount, setCompletedCount] = useState(0)

  const selectedKeys = useMemo(() => Object.keys(selected), [selected])
  const activeResult = activeTab ? results[activeTab] : null
  const activePreset = activeTab ? PLATFORM_PRESETS[activeTab] : null
  const groups = useMemo(() => [...new Set(Object.values(PLATFORM_PRESETS).map((preset) => preset.group))], [])

  const togglePreset = useCallback((key) => {
    setSelected((current) => {
      const next = { ...current }
      if (next[key]) delete next[key]
      else next[key] = true
      return next
    })
    setActiveTab(current => current || key)
  }, [])

  const selectGroup = useCallback((group) => {
    const next = {}
    Object.entries(PLATFORM_PRESETS).forEach(([key, preset]) => {
      if (preset.group === group) next[key] = true
    })
    setSelected(next)
    setActiveTab(Object.keys(next)[0] || null)
  }, [])

  const selectAll = useCallback(() => {
    const next = {}
    Object.keys(PLATFORM_PRESETS).forEach((key) => { next[key] = true })
    setSelected(next)
    setActiveTab(Object.keys(PLATFORM_PRESETS)[0])
  }, [])

  const clearAll = useCallback(() => {
    setSelected({})
    setResults({})
    setActiveTab(null)
    setNotice('')
    setCompletedCount(0)
  }, [])

  const fetchOne = useCallback(async (key) => {
    const preset = PLATFORM_PRESETS[key]
    const url = makeUrl(preset.url, keyword)

    const fetchResponse = await fetch(`${API}/api/fetch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url,
        fetcher: preset.fetcher,
        options: { headless: false, timeout: 60000, network_idle: false },
      }),
    })
    const fetched = await fetchResponse.json().catch(() => null)
    if (!fetchResponse.ok || !fetched?.success) {
      throw new Error(firstUsefulError(fetched, '页面抓取失败'))
    }

    const extractResponse = await fetch(`${API}/api/extract`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        content: fetched.content,
        selector: preset.selector,
        fields: preset.fields,
        base_url: fetched.url || url,
      }),
    })
    const extracted = await extractResponse.json().catch(() => null)
    if (!extractResponse.ok || !extracted?.success) {
      throw new Error(firstUsefulError(extracted, '数据提取失败'))
    }

    return {
      key,
      ...extracted,
      url: fetched.url || url,
      cdp: fetched.cdp,
      fetcher_used: fetched.fetcher_used,
      finishedAt: new Date().toLocaleTimeString(),
    }
  }, [keyword])

  const retryOne = useCallback(async (key) => {
    setResults((current) => ({
      ...current,
      [key]: { key, loading: true, fields: Object.keys(PLATFORM_PRESETS[key].fields), data: [] },
    }))

    try {
      const result = await fetchOne(key)
      setResults((current) => ({ ...current, [key]: result }))
      setCompletedCount(c => c + 1)
    } catch (error) {
      setResults((current) => ({
        ...current,
        [key]: {
          key,
          success: false,
          error: error.message,
          fields: Object.keys(PLATFORM_PRESETS[key].fields),
          data: [],
        },
      }))
    }
  }, [fetchOne])

  const runSearch = useCallback(async () => {
    const keys = Object.keys(selected)
    if (!keys.length || !keyword.trim()) return

    setLoading(true)
    setNotice(`开始采集 ${keys.length} 个平台${parallelMode ? '（并行模式）' : '（串行模式）'}。需要登录的平台会复用已打开的 Edge 调试窗口。`)
    setResults({})
    setActiveTab(keys[0])
    setCompletedCount(0)

    // 初始化所有平台为 loading 状态
    const initialResults = {}
    keys.forEach(key => {
      initialResults[key] = {
        key,
        loading: true,
        fields: Object.keys(PLATFORM_PRESETS[key].fields),
        data: [],
      }
    })
    setResults(initialResults)

    const handleResult = (key, result) => {
      setResults((current) => ({ ...current, [key]: result }))
      setCompletedCount(c => c + 1)
    }

    const handleError = (key, error) => {
      setResults((current) => ({
        ...current,
        [key]: {
          key,
          success: false,
          error: error.message,
          fields: Object.keys(PLATFORM_PRESETS[key].fields),
          data: [],
        },
      }))
      setCompletedCount(c => c + 1)
    }

    if (parallelMode) {
      // 并行采集
      const promises = keys.map(async (key) => {
        try {
          const result = await fetchOne(key)
          handleResult(key, result)
        } catch (error) {
          handleError(key, error)
        }
      })
      await Promise.all(promises)
    } else {
      // 串行采集
      for (const key of keys) {
        try {
          const result = await fetchOne(key)
          handleResult(key, result)
        } catch (error) {
          handleError(key, error)
        }
      }
    }

    setLoading(false)
    setNotice('采集完成。若某个平台为空，先在 Edge 登录并确认能看到搜索结果，再重试该平台。')
  }, [selected, keyword, parallelMode, fetchOne])

  const handleKeyDown = useCallback((e) => {
    if (e.key === 'Enter' && !loading && selectedKeys.length && keyword.trim()) {
      runSearch()
    }
  }, [loading, selectedKeys.length, keyword, runSearch])

  // 计算成功/失败数量
  const stats = useMemo(() => {
    let success = 0
    let failed = 0
    let total = 0
    Object.values(results).forEach(r => {
      total++
      if (r?.success) success++
      else if (r?.error) failed++
    })
    return { success, failed, total }
  }, [results])

  return (
    <main className="app-shell">
      <section className="topbar">
        <div>
          <p className="eyebrow">Scrapling Web UI</p>
          <h1>多平台采集助手</h1>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, color: '#52606d', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={parallelMode}
              onChange={(e) => setParallelMode(e.target.checked)}
            />
            并行采集
          </label>
          <div className="status-pill">接口 {API}</div>
        </div>
      </section>

      <section className="control-band">
        <div className="search-row">
          <label className="field-label" htmlFor="keyword">搜索关键词</label>
          <input
            id="keyword"
            className="keyword-input"
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入关键词，按回车开始采集"
          />
          <button
            className="primary-button"
            type="button"
            disabled={loading || !selectedKeys.length || !keyword.trim()}
            onClick={runSearch}
          >
            {loading ? `采集中 (${completedCount}/${selectedKeys.length})...` : `开始采集 (${selectedKeys.length})`}
          </button>
        </div>

        <div className="quick-actions">
          {groups.map((group) => (
            <button key={group} type="button" className="ghost-button" onClick={() => selectGroup(group)}>{group}</button>
          ))}
          <button type="button" className="ghost-button" onClick={selectAll}>全选</button>
          <button type="button" className="ghost-button" onClick={clearAll}>清空</button>
        </div>
      </section>

      <section className="preset-grid" aria-label="平台预设">
        {Object.entries(PLATFORM_PRESETS).map(([key, preset]) => (
          <button
            key={key}
            type="button"
            className={`preset-card ${selected[key] ? 'selected' : ''}`}
            onClick={() => togglePreset(key)}
          >
            <span className="preset-name">{preset.label}</span>
            <span className="preset-meta">{preset.group} · {preset.login ? '建议先登录 Edge' : '可直接采集'}</span>
            <span className="preset-selector">{preset.selector}</span>
          </button>
        ))}
      </section>

      {notice && <section className="notice">{notice}</section>}

      <section className="results-layout">
        <aside className="result-tabs">
          {selectedKeys.length === 0 && <div className="empty-state">先选择一个平台。</div>}
          {selectedKeys.map((key) => {
            const preset = PLATFORM_PRESETS[key]
            const result = results[key]
            const count = result?.success ? result.count : 0
            return (
              <button
                key={key}
                type="button"
                className={`tab-button ${activeTab === key ? 'active' : ''}`}
                onClick={() => setActiveTab(key)}
              >
                <span>{preset.label}</span>
                <small>{result?.loading ? '进行中' : result?.error ? '失败' : result?.success ? `${count} 条` : '待采集'}</small>
              </button>
            )
          })}
        </aside>

        <section className="result-panel">
          {!activePreset && <div className="empty-state">选择平台后，采集结果会显示在这里。</div>}

          {activePreset && (
            <>
              <div className="result-header">
                <div>
                  <h2>{activePreset.label}</h2>
                  <p>{activePreset.login ? '如果结果为空，请先在 Edge 中登录该平台。' : '该平台通常不需要登录。'}</p>
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {activeResult?.error && !activeResult?.loading && (
                    <button
                      type="button"
                      className="ghost-button"
                      onClick={() => retryOne(activeTab)}
                      disabled={loading}
                    >
                      重试
                    </button>
                  )}
                  {activeResult?.success && activeResult?.data?.length > 0 && (
                    <>
                      <button
                        type="button"
                        className="ghost-button"
                        onClick={() => exportToCsv(activeResult, activeTab)}
                      >
                        导出 CSV
                      </button>
                      <button
                        type="button"
                        className="ghost-button"
                        onClick={() => exportToJson(activeResult, activeTab)}
                      >
                        导出 JSON
                      </button>
                    </>
                  )}
                  <button className="ghost-button" type="button" onClick={() => setShowAdvanced((value) => !value)}>
                    {showAdvanced ? '隐藏选择器' : '查看选择器'}
                  </button>
                </div>
              </div>

              {showAdvanced && (
                <pre className="advanced-box">{JSON.stringify({ selector: activePreset.selector, fields: activePreset.fields }, null, 2)}</pre>
              )}

              {activeResult?.loading && <div className="empty-state">正在采集，请稍等...</div>}
              {activeResult?.error && (
                <div className="error-box">
                  <p style={{ marginBottom: 8 }}>{activeResult.error}</p>
                </div>
              )}
              {activeResult?.success && <ResultTable result={activeResult} platform={activeTab} />}
              {!activeResult && <div className="empty-state">点击"开始采集"后显示结果。</div>}
            </>
          )}
        </section>
      </section>
    </main>
  )
}

function ResultTable({ result, platform }) {
  const fields = result.fields || []
  const rows = result.data || []

  return (
    <div>
      <div className="result-summary">
        <span>找到 <strong>{result.count}</strong> 条</span>
        <span>{result.fetcher_used}{result.cdp ? ' · Edge 登录模式' : ''}</span>
        <span>{result.finishedAt}</span>
      </div>

      {rows.length === 0 ? (
        <div className="empty-state">没有提取到数据。可以先确认页面是否需要登录或选择器是否变化。</div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>{fields.map((field) => <th key={field}>{field}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {fields.map((field) => {
                    const value = row[field] || ''
                    if (looksLikeImage(value, field)) {
                      return (
                        <td key={field} className="image-cell">
                          {value ? <img src={value} alt="cover" loading="lazy" referrerPolicy="no-referrer" /> : <span className="muted">无</span>}
                        </td>
                      )
                    }
                    if (isUrl(value) || field === 'link' || field === 'bv') {
                      const href = field === 'bv' && !value.startsWith('http')
                        ? `https://www.bilibili.com/video/${value}`
                        : value
                      return (
                        <td key={field}>
                          {value ? <a href={href} target="_blank" rel="noreferrer">打开链接</a> : <span className="muted">无</span>}
                        </td>
                      )
                    }
                    return <td key={field} title={String(value)}>{String(value).slice(0, 160) || <span className="muted">无</span>}</td>
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
