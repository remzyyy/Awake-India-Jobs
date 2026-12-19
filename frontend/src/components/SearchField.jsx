import { useEffect, useRef, useState } from 'react'

/** Search input with its own suggestion dropdown (keyboard: arrows, Enter, Esc). */
export default function SearchField({ icon, label, placeholder, value, onChange, fetcher }) {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState([])
  const [active, setActive] = useState(-1)
  const seq = useRef(0)
  const id = useRef('sb-' + Math.random().toString(36).slice(2)).current
  useEffect(() => {
    if (!open) return
    const n = ++seq.current
    const t = setTimeout(() => fetcher(value).then((r) => n === seq.current && (setItems(r || []), setActive(-1))).catch(() => setItems([])), 150)
    return () => clearTimeout(t)
  }, [value, open]) // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (v) => { onChange(v); setOpen(false) }
  function onKey(e) {
    if (!open || !items.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => (a + 1) % items.length) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => (a - 1 + items.length) % items.length) }
    else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); pick(items[active]) }
    else if (e.key === 'Escape') setOpen(false)
  }
  const show = open && items.length > 0
  return (
    <div className="sb-field">
      <label className="sb-box">
        {icon}
        <input aria-label={label} placeholder={placeholder} value={value} autoComplete="off" role="combobox" aria-expanded={show} aria-controls={id}
          aria-activedescendant={active >= 0 ? `${id}-${active}` : undefined}
          onChange={(e) => { onChange(e.target.value); setOpen(true) }} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={onKey} />
      </label>
      {show && (
        <ul className="sb-menu" id={id} role="listbox">
          {items.map((it, i) => (
            <li key={it} id={`${id}-${i}`} role="option" aria-selected={i === active} className={i === active ? 'active' : ''}
              onMouseDown={(e) => { e.preventDefault(); pick(it) }} onMouseEnter={() => setActive(i)}>{icon}<span>{it}</span></li>
          ))}
        </ul>
      )}
    </div>
  )
}
