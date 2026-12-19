import { useRef } from 'react'

/** Tiny, safe formatting: **bold**, *italic* and "- " bullet lists. Rendered as React elements (never as raw HTML). */
function inline(text, key) {
  return text.split(/(\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g).map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={key + i}>{part.slice(2, -2)}</strong>
    if (/^\*[^*]+\*$/.test(part)) return <em key={key + i}>{part.slice(1, -1)}</em>
    return part
  })
}

export function RichText({ text }) {
  const blocks = []
  let list = null
  ;(text || '').split(/\r?\n/).forEach((line, i) => {
    const m = line.match(/^\s*[-•]\s+(.*)$/)
    if (m) { if (!list) { list = []; blocks.push({ type: 'ul', items: list }) } list.push(m[1]); return }
    list = null
    blocks.push({ type: line.trim() ? 'p' : 'gap', text: line, i })
  })
  return (
    <div className="rich">
      {blocks.map((b, i) => b.type === 'ul' ? <ul key={i}>{b.items.map((t, k) => <li key={k}>{inline(t, `${i}-${k}-`)}</li>)}</ul>
        : b.type === 'p' ? <p key={i}>{inline(b.text, `${i}-`)}</p> : <div key={i} className="rich-gap" />)}
    </div>
  )
}

const I = (d) => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>

export function RichEditor({ id, value, onChange, children }) {
  const ref = useRef()
  function wrap(before, after = before) {
    const el = ref.current
    const s = el.selectionStart, e = el.selectionEnd
    const sel = value.slice(s, e) || 'text'
    onChange(value.slice(0, s) + before + sel + after + value.slice(e))
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(s + before.length, s + before.length + sel.length) })
  }
  function bullets() {
    const el = ref.current
    const s = el.selectionStart, e = el.selectionEnd
    const start = value.lastIndexOf('\n', s - 1) + 1
    const end = e + (value.indexOf('\n', e) === -1 ? value.length - e : value.indexOf('\n', e) - e)
    const chunk = value.slice(start, end).split('\n').map((l) => (/^\s*-\s/.test(l) ? l : '- ' + l)).join('\n')
    onChange(value.slice(0, start) + chunk + value.slice(end))
    requestAnimationFrame(() => el.focus())
  }
  return (
    <div className="editor">
      <div className="editor-bar" role="toolbar" aria-label="Formatting">
        <button type="button" onClick={() => wrap('**')} aria-label="Bold" title="Bold"><strong>B</strong></button>
        <button type="button" onClick={() => wrap('*')} aria-label="Italic" title="Italic"><em>I</em></button>
        <button type="button" onClick={bullets} aria-label="Bulleted list" title="Bulleted list">{I(<><path d="M9 6h12M9 12h12M9 18h12" /><circle cx="4" cy="6" r="1" /><circle cx="4" cy="12" r="1" /><circle cx="4" cy="18" r="1" /></>)}</button>
        <span style={{ flex: 1 }} />
        <button type="button" onClick={() => value && confirm('Clear the description?') && onChange('')} aria-label="Clear" title="Clear">{I(<><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" /></>)}</button>
        {children}
      </div>
      <textarea id={id} ref={ref} value={value} onChange={(e) => onChange(e.target.value)} maxLength={10000} aria-label="Job description" />
    </div>
  )
}
