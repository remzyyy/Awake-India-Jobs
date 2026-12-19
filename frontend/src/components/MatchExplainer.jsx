import { useFetch } from '../api'
import { Skeleton } from './ui'

/** "82% match, because ..." plus a skill-gap plan: what adding the missing skills does, with free learning links. */
export default function MatchExplainer({ jobId }) {
  const { data: g, loading, error } = useFetch(`/jobs/${jobId}/gap-plan`)
  if (loading) return <Skeleton n={1} h={110} />
  if (error || !g) return null
  const cls = g.score >= 70 ? 'hi' : g.score >= 45 ? 'mid' : 'lo'
  return (
    <section className="explain" aria-label="Why this match">
      <h3 style={{ marginBottom: 4 }}><span className={`match ${cls}`}>✨ {Math.round(g.score)}% match</span> <span className="muted small">because</span></h3>
      <ul className="why">
        {g.breakdown.map((b) => (
          <li key={b.label}>
            <div className="spread small"><span><strong>{b.label}</strong> <span className="muted">· {b.note}</span></span><span>{b.score}%</span></div>
            <div className="meter" role="img" aria-label={`${b.label} ${b.score}%`}><div style={{ width: b.score + '%' }} /></div>
          </li>))}
      </ul>
      {g.matched.length > 0 && <div className="small">You have: {g.matched.map((s) => <span key={s} className="chip ok">{s}</span>)}</div>}
      {g.steps.length > 0 ? (
        <div className="gap">
          <h3 style={{ margin: '12px 0 4px' }}>Add {g.steps.slice(0, 2).map((s) => s.skill).join(' and ')} and you could reach <span style={{ color: 'var(--accent)' }}>{Math.round(g.projected)}%</span></h3>
          {g.steps.map((s) => (
            <div key={s.skill} className="step">
              <div className="spread"><strong>{s.skill}</strong><span className="chip ok">{s.gain > 0 ? `+${s.gain}%` : 'same'} → {Math.round(s.score_after)}%</span></div>
              <div className="small">{s.resources.map((r) => <a key={r.url} href={r.url} target="_blank" rel="noopener noreferrer" className="res-link">📚 {r.title} <span className="muted">(free)</span></a>)}</div>
            </div>))}
        </div>
      ) : <p className="small muted" style={{ marginTop: 8 }}>You already have every skill listed for this job.</p>}
    </section>
  )
}
