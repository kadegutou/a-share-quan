import { useState, useEffect, useCallback } from 'react'
import './App.css'

const API = ''

function App() {
  const [code, setCode] = useState('000001')
  const [startDate, setStartDate] = useState('20150101')
  const [endDate, setEndDate] = useState(new Date().toISOString().slice(0,10).replace(/-/g,''))
  const [threshold, setThreshold] = useState(0.55)
  const [doUniverse, setDoUniverse] = useState(true)
  const [targetWeight, setTargetWeight] = useState(1)
  const [extraCodes, setExtraCodes] = useState('')
  const [doOptimize, setDoOptimize] = useState(false)
  const [slEnabled, setSlEnabled] = useState(true)
  const [slPct, setSlPct] = useState(5)
  const [tpPct, setTpPct] = useState(10)
  const [dynamicSlTp, setDynamicSlTp] = useState(true)
  const [dynamicThreshold, setDynamicThreshold] = useState(true)
  const [qualityEnabled, setQualityEnabled] = useState(true)
  const [extremeEnabled, setExtremeEnabled] = useState(true)
  const [beginnerMode, setBeginnerMode] = useState(true)
  const [pfCash, setPfCash] = useState('50000')
  const [pfHoldings, setPfHoldings] = useState([{ code: '', shares: '', cost: '' }])
  const [pfWatch, setPfWatch] = useState('')
  const [pfResult, setPfResult] = useState(null)
  const [pfLoading, setPfLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('stock')
  const [compareCodes, setCompareCodes] = useState('')
  const [compareData, setCompareData] = useState(null)
  const [top50Quick, setTop50Quick] = useState([])
  const [top50Full, setTop50Full] = useState([])
  const [modelSort, setModelSort] = useState('prob')
  const [history, setHistory] = useState([])
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(false)
  const [initialLoading, setInitialLoading] = useState(true)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [recs, setRecs] = useState([])
  const [dashboard, setDashboard] = useState([])

  const refreshData = useCallback(() => {
    Promise.all([
      fetch(`${API}/api/health`).then(r => r.json()).then(setHealth),
      fetch(`${API}/api/scan?n=6`).then(r => r.json()).then(d => setRecs(d.data || [])),
      fetch(`${API}/api/dashboard?mode=full`).then(r => r.json()).then(d => setDashboard(d.data || [])),
      fetch(`${API}/api/history?days=10`).then(r => r.json()).then(d => setHistory(d.data || [])),
      fetch(`${API}/api/top50?mode=quick`).then(r => r.json()).then(d => setTop50Quick(d.data || [])),
      fetch(`${API}/api/top50?mode=full`).then(r => r.json()).then(d => setTop50Full(d.data || [])),
    ]).finally(() => setInitialLoading(false))
  }, [])

  useEffect(() => {
    refreshData()
    const timer = setInterval(refreshData, 60000) // auto-refresh every 60s
    return () => clearInterval(timer)
  }, [refreshData])

  const runAnalysis = useCallback(async () => {
    setLoading(true); setError(null); setResult(null)
    try {
      const r = await fetch(`${API}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, start_date: startDate, end_date: endDate, threshold, do_universe: doUniverse, do_optimize: doOptimize, extra_codes: extraCodes }),
      })
      const d = await r.json()
      if (d.status === 'ok') setResult(d)
      else setError(d.message)
    } catch {
      setError('无法连接后端服务 (uvicorn api:app --port 8000)')
    }
    setLoading(false)
  }, [code])

  const hl = health?.status === 'healthy' ? '🟢 健康' : health?.status === 'weak' ? '🔴 偏弱' : '🟡 中性'

  return (
    <div className="app">
      <header className="header">
        <h1>📈 A股量化预测系统</h1>
        <div className="header-right">
          {health?.status === 'weak' && <span className="alert-badge">⚠ 大盘偏弱，注意风险控制</span>}
          {health && <span className={`health-badge ${health.status}`}>{hl} | CSI 300: {health.index_close?.toFixed(0)} | 距MA20: {health.vs_ma20_pct > 0 ? '+' : ''}{health.vs_ma20_pct}% | 自动刷新</span>}
        </div>
      </header>

      <div className="main-layout">
        <aside className="sidebar">
          <div className="search-box">
            <div className="mode-switch">
              <button onClick={() => setBeginnerMode(true)} className={beginnerMode ? 'active' : ''}>🌱 新手模式</button>
              <button onClick={() => setBeginnerMode(false)} className={!beginnerMode ? 'active' : ''}>🔧 专家模式</button>
            </div>

            <h3>📊 分析参数</h3>
            <input type="text" value={code} onChange={e => setCode(e.target.value)} placeholder="股票代码 (如 000001)" maxLength={6} />
            <div className="param-row"><label>起始</label><input type="text" value={startDate} onChange={e => setStartDate(e.target.value)} style={{width:80}} /><label>截止</label><input type="text" value={endDate} onChange={e => setEndDate(e.target.value)} style={{width:80}} /></div>

            <button onClick={runAnalysis} disabled={loading} className="btn-primary" style={{marginTop:10}}>{loading ? '⏳ 分析中...' : '🚀 开始分析'}</button>

            {!beginnerMode && (<>
              <h3>🎚️ 仓位阈值</h3>
              <div className="param-row"><label>阈值</label><input type="range" min="0.50" max="0.70" step="0.01" value={threshold} onChange={e => setThreshold(parseFloat(e.target.value))} /><span className="val">{threshold.toFixed(2)}</span></div>

              <h3>📚 训练设置</h3>
              <div className="param-row"><label><input type="checkbox" checked={doUniverse} onChange={e => setDoUniverse(e.target.checked)} /> 同行业联合训练</label>{doUniverse && <input type="number" value={targetWeight} onChange={e => setTargetWeight(parseInt(e.target.value)||1)} min={1} max={10} style={{width:50}} />}</div>
              <input type="text" value={extraCodes} onChange={e => setExtraCodes(e.target.value)} placeholder="额外股票 (如 600036)" style={{fontSize:'.78rem',margin:'4px 0'}} />
              <div className="param-row"><label><input type="checkbox" checked={doOptimize} onChange={e => setDoOptimize(e.target.checked)} /> Optuna 超参优化</label></div>

              <h3>🛡️ 止损止盈</h3>
              <div className="param-row"><label><input type="checkbox" checked={slEnabled} onChange={e => setSlEnabled(e.target.checked)} /> 启用</label><span>止损{slPct}% / 止盈{tpPct}%</span></div>
              <div className="param-row"><label>止损%</label><input type="range" min="1" max="15" step="0.5" value={slPct} onChange={e => setSlPct(parseFloat(e.target.value))} /><span className="val">{slPct}%</span></div>
              <div className="param-row"><label>止盈%</label><input type="range" min="2" max="30" step="0.5" value={tpPct} onChange={e => setTpPct(parseFloat(e.target.value))} /><span className="val">{tpPct}%</span></div>

              <h3>🎚️ 动态自适应</h3>
              <div className="param-row"><label><input type="checkbox" checked={dynamicSlTp} onChange={e => setDynamicSlTp(e.target.checked)} /> ATR动态止损止盈</label></div>
              <div className="param-row"><label><input type="checkbox" checked={dynamicThreshold} onChange={e => setDynamicThreshold(e.target.checked)} /> 动态仓位阈值</label></div>
              <div className="param-row"><label><input type="checkbox" checked={qualityEnabled} onChange={e => setQualityEnabled(e.target.checked)} /> 信号质量跟踪</label></div>
              <div className="param-row"><label><input type="checkbox" checked={extremeEnabled} onChange={e => setExtremeEnabled(e.target.checked)} /> 极端检测</label></div>
            </>)}
          </div>

          <div className="portfolio-box">
            <h3>💰 我的持仓</h3>
            <input type="number" value={pfCash} onChange={e => setPfCash(e.target.value)} placeholder="可用资金 (元)" />
            {pfHoldings.map((h, i) => (
              <div key={i} className="holding-row">
                <input type="text" placeholder="代码" value={h.code} onChange={e => { const n = [...pfHoldings]; n[i] = { ...n[i], code: e.target.value }; setPfHoldings(n) }} style={{ width: 70 }} />
                <input type="number" placeholder="股数" value={h.shares} onChange={e => { const n = [...pfHoldings]; n[i] = { ...n[i], shares: e.target.value }; setPfHoldings(n) }} style={{ width: 70 }} />
                <input type="number" placeholder="成本" value={h.cost} onChange={e => { const n = [...pfHoldings]; n[i] = { ...n[i], cost: e.target.value }; setPfHoldings(n) }} style={{ width: 70 }} step="0.01" />
                {pfHoldings.length > 1 && <button onClick={() => setPfHoldings(pfHoldings.filter((_, j) => j !== i))} className="btn-sm">✕</button>}
              </div>
            ))}
            <button onClick={() => setPfHoldings([...pfHoldings, { code: '', shares: '', cost: '' }])} className="btn-sm">+ 添加持仓</button>
            <input type="text" value={pfWatch} onChange={e => setPfWatch(e.target.value)} placeholder="关注列表 (代码逗号分隔，未持有想买入)" style={{ width: '100%', padding: '6px 8px', border: '1px solid #ddd', borderRadius: 4, fontSize: '.8rem', marginTop: 6 }} />
            <button onClick={() => { setPfHoldings([{code:'000001',shares:'1000',cost:'10.50'},{code:'600519',shares:'50',cost:'1280'}]); setPfCash('80000'); setPfWatch('000858,600036') }} className="btn-sm" style={{background:'#fff3e0',marginTop:4}}>📝 填入示例数据</button>
            <button onClick={async () => {
              setPfLoading(true)
              const r = await fetch(`${API}/api/portfolio-advice`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cash: parseFloat(pfCash) || 0, holdings: pfHoldings.filter(h => h.code && h.shares).map(h => ({ code: h.code, shares: parseInt(h.shares) || 0, avg_cost: parseFloat(h.cost) || 0 })), watch_codes: pfWatch.split(',').map(c => c.trim()).filter(c => c) }) })
              const d = await r.json()
              setPfResult(d); setPfLoading(false); setActiveTab('portfolio')
            }} disabled={pfLoading} className="btn-primary" style={{ marginTop: 6 }}>{pfLoading ? '⏳ 分析中...' : '📊 生成持仓建议'}</button>
          </div>

          <div className="recs">
            <h3>🔥 趋势推荐</h3>
            {recs.map(r => (
              <div key={r.code} className={`rec-card ${r.direction}`} onClick={() => setCode(r.code)}>
                <div className="rec-code">{r.code} <small>{r.name}</small></div>
                <div className="rec-info"><span>{r.direction === 'bullish' ? '📈' : r.direction === 'bearish' ? '📉' : '➡️'}</span><span>得分 {r.score}</span><span>{r.close?.toFixed(2)}</span></div>
              </div>
            ))}
          </div>

          <div className="dashboard-mini">
            <h3>📋 全市场概览</h3>
            <table><thead><tr><th>代码</th><th>名称</th><th>方向</th><th>得分</th></tr></thead>
              <tbody>{dashboard.slice(0, 10).map(d => (
                <tr key={d.code} onClick={() => setCode(d.code)} className={d.direction === 'bullish' ? 'row-bull' : d.direction === 'bearish' ? 'row-bear' : ''}>
                  <td>{d.code}</td><td>{d.name}</td><td>{d.direction === 'bullish' ? '📈' : d.direction === 'bearish' ? '📉' : '➡️'}</td><td>{d.score}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </aside>

        <main className="content">
          {/* Tab bar */}
          <div className="tab-bar">
            <button className={`tab-btn ${activeTab === 'stock' ? 'active' : ''}`} onClick={() => setActiveTab('stock')}>
              📈 单股分析
            </button>
            <button className={`tab-btn ${activeTab === 'portfolio' ? 'active' : ''}`} onClick={() => setActiveTab('portfolio')}>
              💰 持仓分析
              {pfResult && pfResult.status === 'ok' && <span className="tab-badge">{pfResult.summary?.advice_count || 0}只</span>}
            </button>
          </div>

          {error && <div className="error-box">⚠ {error}</div>}

          {/* Stock tab */}
          {activeTab === 'stock' && (
          <>
          {!result && !error && (
            <div className="welcome">
              <h2>欢迎使用 A股量化预测系统</h2>
              <p>左侧选择股票代码，点击「开始分析」查看完整报告</p>
              <p>💰 <strong>我的持仓</strong>：输入当前持股和可用资金，生成具体买卖建议</p>
              <p className="hint">← 左侧栏滚动可见持仓管理 | LightGBM + 37特征 + Isotonic校准 | AUC: 0.77</p>
            </div>
          )}

          {result && (
            <>
              {/* Beginner-friendly summary */}
              {beginnerMode && (
                <div className="beginner-summary">
                  <h2>
                    {result.forward_prob > 0.55 ? '🟢 建议买入' : result.forward_prob > 0.50 ? '🟡 建议关注' : result.forward_prob > 0.40 ? '⚪ 方向不明' : '🔴 建议回避'}
                    <span style={{fontSize:'.85rem',color:'#888',marginLeft:12}}>{result.code} {result.name}</span>
                  </h2>
                  <div className="risk-bar-container">
                    <span style={{fontSize:'.8rem'}}>风险等级：</span>
                    <div className="risk-bar">
                      <div className={`risk-fill ${result.advice?.risk_level === '高' ? 'high' : result.advice?.risk_level === '中' ? 'mid' : 'low'}`}
                        style={{width: result.advice?.risk_level === '高' ? '100%' : result.advice?.risk_level === '中' ? '60%' : '30%'}} />
                    </div>
                    <span style={{fontWeight:600,fontSize:'.85rem'}}>{result.advice?.risk_level || '中'}</span>
                  </div>
                  <p className="plain-advice">
                    {result.forward_prob > 0.55
                      ? `模型认为该股票未来上涨的可能性较大。当前价格 ¥${result.last_close}，建议买入仓位不超过 ${result.advice?.position_pct || 20}%。如果买入，止损价 ¥${result.advice?.stop_loss}，止盈价 ¥${result.advice?.take_profit}。`
                      : result.forward_prob > 0.50
                      ? `模型对该股票持中性偏乐观态度。上涨概率略高于一半，但信号不够强，建议先关注，等概率超过 55% 再考虑入场。`
                      : result.forward_prob > 0.40
                      ? `模型对该股票方向判断不够明确。上涨概率 ${(result.forward_prob * 100).toFixed(1)}%，略低于一半，市场短期方向不明朗。已有持仓可继续持有，未入场建议观望。`
                      : `模型认为该股票下跌风险较高（上涨概率仅 ${(result.forward_prob * 100).toFixed(1)}%）。当前不建议买入。如果你已经持有，建议考虑减仓或设置止损。`
                    }
                  </p>
                  {result.advice?.reasons?.length > 0 && (
                    <div className="beginner-reasons">
                      <strong>这样判断的原因：</strong>
                      <ul>{result.advice.reasons.slice(0, 3).map((r,i) => <li key={i}>{r}</li>)}</ul>
                    </div>
                  )}
                </div>
              )}

              <div className="forward-card">
                <h2>🔮 明日预测</h2>
                <div className="forward-grid">
                  <div className="f-item"><span className="f-label">股票</span><span className="f-value">{result.code} {result.name}</span></div>
                  <div className="f-item"><span className="f-label">收盘</span><span className="f-value">{result.last_close?.toFixed(2)}</span></div>
                  <div className="f-item"><span className="f-label">上涨概率</span><span className="f-value">{result.forward_prob?.toFixed(4)}</span></div>
                  <div className="f-item"><span className="f-label">建议</span><span className={`f-action ${result.forward_prob > 0.55 ? 'buy' : result.forward_prob > 0.40 ? '' : 'wait'}`}>{result.forward_prob > 0.55 ? '🟢 买入' : result.forward_prob > 0.50 ? '🟡 关注' : result.forward_prob > 0.40 ? '⚪ 观望' : '🔴 回避'}</span></div>
                </div>
              </div>

              <div className="metrics-grid">
                {[
                  ['AUC', result.test_auc], ['总收益', (result.metrics?.total_return_pct ?? '?') + '%'],
                  ['买入持有', (result.metrics?.buy_hold_return_pct ?? '?') + '%'], ['最大回撤', (result.metrics?.max_drawdown_pct ?? '?') + '%'],
                  ['夏普', result.metrics?.sharpe_ratio ?? '?'], ['Sortino', result.metrics?.sortino_ratio ?? '?'],
                  ['胜率', result.metrics?.win_rate ?? '?'], ['盈亏比', result.metrics?.profit_loss_ratio ?? '?'],
                  ['持仓天数', result.metrics?.avg_hold_days ?? '?'], ['交易笔数', result.metrics?.n_completed_trades ?? '?'],
                ].map(([label, val]) => (
                  <div key={label} className="metric"><span>{label}</span><strong>{val}</strong></div>
                ))}
              </div>

              {/* Trading advice if available */}
              {result.advice && (
                <div className="advice-panel">
                  <h3>📋 详细交易建议</h3>
                  <div className="advice-grid">
                    <div className="advice-item"><span>建议操作</span><strong className={`action-${result.advice.action.includes('做多') || result.advice.action.includes('加仓') ? 'buy' : 'wait'}`}>{result.advice.action}</strong></div>
                    <div className="advice-item"><span>仓位比例</span><strong>{result.advice.position_pct}%</strong></div>
                    <div className="advice-item"><span>入场价</span><strong>{result.advice.entry_price}</strong></div>
                    <div className="advice-item"><span>止损价</span><strong className="text-red">{result.advice.stop_loss} (-{result.advice.sl_pct}%)</strong></div>
                    <div className="advice-item"><span>止盈价</span><strong className="text-green">{result.advice.take_profit} (+{result.advice.tp_pct}%)</strong></div>
                    <div className="advice-item"><span>预期持股</span><strong>{result.advice.expected_hold_days} 天</strong></div>
                    <div className="advice-item"><span>市场状态</span><strong>{result.advice.regime}</strong></div>
                    <div className="advice-item"><span>风险等级</span><strong>{result.advice.risk_level}</strong></div>
                  </div>
                  {result.advice.reasons?.length > 0 && (
                    <div className="advice-reasons">
                      <strong>决策依据：</strong>
                      <ul>{result.advice.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                    </div>
                  )}
                  {result.advice.exit_conditions?.length > 0 && (
                    <div className="advice-exit">
                      <strong>退出条件：</strong>
                      <ul>{result.advice.exit_conditions.map((e, i) => <li key={i}>{e}</li>)}</ul>
                    </div>
                  )}
                </div>
              )}

              {beginnerMode && (
                <div className="next-steps">
                  <h3>📋 接下来你可以：</h3>
                  <div className="steps-grid">
                    <div className="step-item"><span className="step-num">1</span> 在左侧「我的持仓」输入实际持股和现金</div>
                    <div className="step-item"><span className="step-num">2</span> 点击「生成持仓建议」查看是否需要调仓</div>
                    <div className="step-item"><span className="step-num">3</span> 交易后记录：<code>python trade_log.py buy 代码 股数 价格</code></div>
                    <div className="step-item"><span className="step-num">4</span> 每天收盘后刷新页面，跟踪最新信号</div>
                  </div>
                </div>
              )}

              <div className="feature-imp">
                <h3>特征重要性 TOP 10</h3>
                <div className="imp-bars">
                  {result.feature_importance?.slice(0, 10).map((f, i) => (
                    <div key={i} className="imp-row">
                      <span className="imp-name">{f.feature}</span>
                      <div className="imp-bar-bg"><div className="imp-bar-fill" style={{ width: `${Math.min(f.importance * 20, 200)}px` }} /></div>
                      <span className="imp-val">{f.importance.toFixed(0)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
          </>)}

          {/* Portfolio tab */}
          {activeTab === 'portfolio' && (
            <>
              {pfResult && pfResult.status === 'ok' ? (
                <div className="portfolio-result">
                  <h3>📊 持仓建议 <small style={{fontSize:'.75rem',color:'#888',fontWeight:400}}>数据截至 {pfResult.advice?.[0]?.close_date || '最新交易日'}</small></h3>

                  <div className="pf-cards">
                    <div className="pf-card">
                      <span className="pf-card-label">总资产</span>
                      <span className="pf-card-val">¥{pfResult.summary.total_value_before?.toLocaleString()}</span>
                      <span className="pf-card-sub">现金 ¥{pfResult.summary.cash?.toLocaleString()}</span>
                    </div>
                    <div className="pf-card">
                      <span className="pf-card-label">总盈亏</span>
                      <span className={`pf-card-val ${(pfResult.summary.total_profit || 0) >= 0 ? 'pf-profit-up' : 'pf-profit-down'}`}>
                        {(pfResult.summary.total_profit || 0) >= 0 ? '+' : ''}¥{(pfResult.summary.total_profit || 0).toLocaleString()}
                      </span>
                      <span className="pf-card-sub">{(pfResult.summary.total_profit_pct || 0) >= 0 ? '+' : ''}{pfResult.summary.total_profit_pct}%</span>
                    </div>
                    <div className="pf-card">
                      <span className="pf-card-label">风险评分</span>
                      <span className="pf-card-val">{pfResult.risk_detail?.risk_level === '高' ? '🔴' : pfResult.risk_detail?.risk_level === '中' ? '🟡' : '🟢'} {pfResult.risk_detail?.risk_score || '-'}分</span>
                      <span className="pf-card-sub">{pfResult.risk_detail?.risk_level === '高' ? '偏高风险' : pfResult.risk_detail?.risk_level === '中' ? '中等风险' : '较低风险'}</span>
                    </div>
                    <div className="pf-card">
                      <span className="pf-card-label">持仓数</span>
                      <span className="pf-card-val">{pfResult.risk_detail?.n_positions || 0}只</span>
                      <span className="pf-card-sub">{pfResult.summary.advice_count}只分析</span>
                    </div>
                  </div>

                  <div className="pf-risk-row">
                    <span style={{fontWeight:600,fontSize:'.85rem'}}>风险仪表</span>
                    <div className="pf-risk-gauge">
                      <span style={{fontSize:'.75rem'}}>低</span>
                      <div className="pf-risk-bar">
                        <div className="pf-risk-dot" style={{left: `${pfResult.risk_detail?.risk_score || 30}%`}} />
                      </div>
                      <span style={{fontSize:'.75rem'}}>高</span>
                    </div>
                    <span className="pf-risk-num">{pfResult.risk_detail?.risk_score || '-'}分</span>
                  </div>

                  {pfResult.risk_detail?.sector_concentration?.length > 0 && (
                    <div className="pf-sector-chart">
                      <svg width="80" height="80" viewBox="0 0 40 40">
                        {(() => {
                          const sectors = pfResult.risk_detail.sector_concentration;
                          const colors = ['#1a237e','#4caf50','#ff9800','#f44336','#2196f3','#9c27b0','#00bcd4','#795548'];
                          let cum = 0;
                          return sectors.map((s, i) => {
                            const startAngle = cum * Math.PI * 2;
                            cum += s.weight;
                            const endAngle = cum * Math.PI * 2;
                            const r = 16, cx = 20, cy = 20;
                            const x1 = cx + r * Math.sin(startAngle);
                            const y1 = cy - r * Math.cos(startAngle);
                            const x2 = cx + r * Math.sin(endAngle);
                            const y2 = cy - r * Math.cos(endAngle);
                            const large = (s.weight > 0.5) ? 1 : 0;
                            return <path key={i} d={`M${cx},${cy} L${x1},${y1} A${r},${r} 0 ${large},1 ${x2},${y2} Z`} fill={colors[i % colors.length]} />;
                          });
                        })()}
                        <circle cx="20" cy="20" r="10" fill="#fff" />
                      </svg>
                      <div className="pf-sector-legend">
                        {pfResult.risk_detail.sector_concentration.map((s, i) => {
                          const colors = ['#1a237e','#4caf50','#ff9800','#f44336','#2196f3','#9c27b0','#00bcd4','#795548'];
                          return <div key={i}><span className="pf-sector-dot" style={{background:colors[i % colors.length]}} />{s.sector} {(s.weight * 100).toFixed(0)}%</div>;
                        })}
                      </div>
                    </div>
                  )}

                  {pfResult.risk_detail?.diversification && (
                    <div className="pf-detail">
                      <strong>分散化评估：</strong>{pfResult.risk_detail.diversification}
                      {pfResult.risk_detail.top_concentration > 0.4 && (
                        <span style={{color:'#f44336',marginLeft:8}}>⚠ 行业集中度偏高</span>
                      )}
                    </div>
                  )}

                  <table className="pf-table">
                    <thead><tr><th>代码</th><th>名称</th><th>现持</th><th>成本</th><th>现价(收盘日)</th><th>盈亏</th><th>建议</th><th>交易</th><th>止损(价/%)</th><th>止盈(价/%)</th></tr></thead>
                    <tbody>{pfResult.advice.map((a, i) => (
                      <tr key={i} className={a.urgent ? 'pf-urgent' : a.action === '加仓' ? 'pf-buy' : a.action === '减仓' ? 'pf-sell' : ''}>
                        <td><strong>{a.code}</strong></td><td>{a.name}</td><td>{a.current_shares}</td>
                        <td>{a.avg_cost}</td><td>{a.close}<br/><small style={{color:'#888'}}>{a.close_date?.slice(5) || ''}</small></td>
                        <td className={a.profit_pct >= 0 ? 'text-green' : 'text-red'}>
                          {a.profit_pct > 0 ? '+' : ''}{a.profit_pct}%<br/>
                          <small>¥{(a.profit_amount || 0).toLocaleString()}</small>
                        </td>
                        <td><strong>{a.urgent ? '⚠ 止损' : a.action}</strong></td>
                        <td>{a.trade_direction} {a.trade_shares > 0 ? a.trade_shares + '股' : ''}</td>
                        <td className="text-red">{a.stop_loss}<br/><small>{a.sl_pct}%</small>{a.sl_triggered ? ' ⚠' : ''}</td>
                        <td className="text-green">{a.take_profit}<br/><small>+{a.tp_pct}%</small>{a.tp_triggered ? ' ✓' : ''}</td>
                      </tr>
                    ))}</tbody>
                  </table>

                  {pfResult.advice.map((a, i) => a.reasons?.length > 0 && (
                    <div key={i} className="pf-reasons">
                      [{a.code} {a.name}] {a.reasons.map((r, j) => (
                        <span key={j} className={r.startsWith('⚠') ? 'urgent-reason' : ''}>{r}{j < a.reasons.length - 1 ? ' | ' : ''}</span>
                      ))}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="welcome">
                  <h2>💰 持仓分析</h2>
                  <p>请在左侧「我的持仓」输入持股信息和可用资金</p>
                  <p>然后点击「生成持仓建议」查看完整分析和买卖建议</p>
                  <p className="hint">支持已持有股票 + 关注列表（未持有但想买入）</p>
                </div>
              )}
            </>
          )}
        </main>
      </div>

      {/* Model Prediction Top 50 */}
      {top50Full.length > 0 && (() => {
        const sortLabel = { prob: '预测概率', score: '综合评分', vol_ratio: '量比活跃度', pred_return: '预期涨幅', pred_amount: '预期涨额' }[modelSort]
        const sorted = [...top50Full].sort((a, b) => {
          if (modelSort === 'prob') return (b.prob || 0) - (a.prob || 0)
          if (modelSort === 'score') return (b.score || 0) - (a.score || 0)
          if (modelSort === 'vol_ratio') return (b.vol_ratio || 0) - (a.vol_ratio || 0)
          if (modelSort === 'pred_return') return (b.pred_return || 0) - (a.pred_return || 0)
          if (modelSort === 'pred_amount') return ((b.pred_return * b.close) || 0) - ((a.pred_return * a.close) || 0)
          return 0
        })
        return (
        <div className="top50-section" style={{maxWidth:1400,margin:'0 auto',width:'100%',padding:'0 20px'}}>
          <div className="compare-section" style={{marginTop:0}}>
            <h3>🤖 模型预测 Top50 <small style={{fontSize:'.75rem',color:'#888',fontWeight:400}}>{top50Full[0]?.date || ''} | 基于LightGBM模型独立预测</small>
              <span className="top50-toggle" style={{marginLeft:16,display:'flex',flexWrap:'wrap',gap:4}}>
                {['prob','score','pred_return','pred_amount','vol_ratio'].map(k => (
                  <button key={k} className={`tab-btn ${modelSort===k?'active':''}`} onClick={()=>setModelSort(k)} style={{fontSize:'.78rem',padding:'4px 10px'}}>
                    {{prob:'按概率',score:'按综合评分',pred_return:'按预期涨幅',pred_amount:'按预期涨额',vol_ratio:'按量比'}[k]}
                  </button>
                ))}
              </span>
            </h3>
            <table className="compare-table">
              <thead><tr>
                <th>#</th><th>代码</th><th>名称</th><th>方向</th><th>概率</th><th>预期涨幅</th><th>操作</th><th>收盘</th><th>RSI</th><th>距MA20</th><th>量比</th>
              </tr></thead>
              <tbody>{sorted.slice(0, 20).map((s, i) => (
                <tr key={i} className={s.direction === 'bullish' ? 'row-green' : s.direction === 'bearish' ? 'row-red' : ''}
                    onClick={() => { setCode(s.code); setActiveTab('stock') }} style={{cursor:'pointer'}}>
                  <td>{i + 1}</td><td><strong>{s.code}</strong></td><td>{s.name}</td>
                  <td>{s.direction === 'bullish' ? '📈' : s.direction === 'bearish' ? '📉' : '➡️'}</td>
                  <td><strong>{s.prob != null ? (s.prob * 100).toFixed(1) + '%' : '-'}</strong></td>
                  <td className={s.pred_return > 0 ? 'text-green' : s.pred_return < 0 ? 'text-red' : ''}>
                    {s.pred_return != null ? (s.pred_return > 0 ? '+' : '') + (s.pred_return * 100).toFixed(2) + '%' : '-'}
                  </td>
                  <td>{s.action || '-'}</td>
                  <td>{s.close?.toFixed(2)}</td><td>{s.rsi}</td>
                  <td className={s.vs_ma20_pct > 0 ? 'text-green' : 'text-red'}>{s.vs_ma20_pct > 0 ? '+' : ''}{s.vs_ma20_pct}%</td>
                  <td>{s.vol_ratio}</td>
                </tr>
              ))}</tbody>
            </table>
            {top50Full.length > 20 && <p style={{textAlign:'center',fontSize:'.8rem',color:'#888',padding:8}}>显示前20只，共{top50Full.length}只 | 当前按{sortLabel}降序 | 点击行可查看单股详情</p>}
          </div>
        </div>
        )
      })()}

      {/* Technical Top 50 */}
      {top50Quick.length > 0 && (
        <div className="top50-section" style={{maxWidth:1400,margin:'0 auto',width:'100%',padding:'0 20px'}}>
          <div className="compare-section" style={{marginTop:0}}>
            <h3>📈 当日技术面 Top50 <small style={{fontSize:'.75rem',color:'#888',fontWeight:400}}>{top50Quick[0]?.date || ''} | 纯技术指标排名 (MA/RSI/量比/波动率)</small></h3>
            <table className="compare-table">
              <thead><tr>
                <th>#</th><th>代码</th><th>名称</th><th>方向</th><th>技术得分</th><th>收盘</th><th>RSI</th><th>距MA20</th><th>量比</th>
              </tr></thead>
              <tbody>{top50Quick.slice(0, 20).map((s, i) => (
                <tr key={i} className={s.direction === 'bullish' ? 'row-green' : s.direction === 'bearish' ? 'row-red' : ''}
                    onClick={() => { setCode(s.code); setActiveTab('stock') }} style={{cursor:'pointer'}}>
                  <td>{s.rank}</td><td><strong>{s.code}</strong></td><td>{s.name}</td>
                  <td>{s.direction === 'bullish' ? '📈' : s.direction === 'bearish' ? '📉' : '➡️'}</td>
                  <td>{s.score}</td>
                  <td>{s.close?.toFixed(2)}</td><td>{s.rsi}</td>
                  <td className={s.vs_ma20_pct > 0 ? 'text-green' : 'text-red'}>{s.vs_ma20_pct > 0 ? '+' : ''}{s.vs_ma20_pct}%</td>
                  <td>{s.vol_ratio}</td>
                </tr>
              ))}</tbody>
            </table>
            {top50Quick.length > 20 && <p style={{textAlign:'center',fontSize:'.8rem',color:'#888',padding:8}}>显示前20只，共{top50Quick.length}只 | 排名按综合技术得分降序 | 点击行可查看单股详情</p>}
          </div>
        </div>
      )}

      {/* Compare section */}
      <div className="compare-section">
        <h3>📊 多股票对比</h3>
        <div className="compare-input">
          <input type="text" value={compareCodes} onChange={e => setCompareCodes(e.target.value)}
            placeholder="输入代码，逗号分隔 (如 000001,600519,300750)" />
          <button onClick={async () => {
            const r = await fetch(`${API}/api/compare?codes=${encodeURIComponent(compareCodes)}`)
            const d = await r.json()
            setCompareData(d.data || [])
          }} disabled={!compareCodes}>对比</button>
        </div>
        {compareData && compareData.length > 0 && (
          <table className="compare-table">
            <thead><tr><th>代码</th><th>名称</th><th>方向</th><th>得分</th><th>收盘</th><th>RSI</th><th>距MA20</th><th>量比</th></tr></thead>
            <tbody>{compareData.map((s, i) => (
              <tr key={i} className={s.direction === 'bullish' ? 'row-green' : s.direction === 'bearish' ? 'row-red' : ''}>
                <td>{s.code}</td><td>{s.name}</td>
                <td>{s.direction === 'bullish' ? '📈' : s.direction === 'bearish' ? '📉' : '➡️'}</td>
                <td>{s.score}</td><td>{s.close}</td><td>{s.rsi}</td>
                <td>{s.vs_ma20_pct > 0 ? '+' : ''}{s.vs_ma20_pct}%</td><td>{s.vol_ratio}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>

      {history.length > 0 && (
        <div className="history-panel">
          <h3>📋 最近信号记录</h3>
          <table><thead><tr><th>日期</th><th>代码</th><th>名称</th><th>概率</th><th>方向</th><th>操作</th></tr></thead>
            <tbody>{history.slice(0, 10).map((h, i) => (
              <tr key={i}>
                <td>{h.date}</td><td>{h.code}</td><td>{h.name}</td>
                <td>{h.prob?.toFixed(4)}</td><td>{h.direction}</td><td>{h.action}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}

      <footer className="footer">⚠ 以上分析仅供参考，不构成投资建议 | 数据: AKShare | 模型: LightGBM + Isotonic</footer>
    </div>
  )
}

export default App
