import { useEffect, useRef, useState } from 'react'

const V = 280 // crop viewport size in px
const OUT = 512 // exported image size in px

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

// Lets the user zoom and drag an image inside a circle, then returns a square JPEG blob.
export default function PhotoCropper({ file, busy, onCancel, onDone }) {
  const [url, setUrl] = useState('')
  const [failed, setFailed] = useState(false)
  const imgRef = useRef()
  const drag = useRef(null)
  const [nat, setNat] = useState(null) // natural size
  const [zoom, setZoom] = useState(1)
  const [pos, setPos] = useState({ x: 0, y: 0 }) // image top-left inside viewport

  useEffect(() => {
    const u = URL.createObjectURL(file)
    setUrl(u); setFailed(false); setNat(null)
    return () => URL.revokeObjectURL(u)
  }, [file])
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && !busy && onCancel()
    document.addEventListener('keydown', k)
    return () => document.removeEventListener('keydown', k)
  }, [busy, onCancel])

  const base = nat ? Math.max(V / nat.w, V / nat.h) : 1
  const dw = nat ? nat.w * base * zoom : V
  const dh = nat ? nat.h * base * zoom : V
  const fit = (x, y, w = dw, h = dh) => ({ x: clamp(x, V - w, 0), y: clamp(y, V - h, 0) })

  function onLoad(e) {
    const w = e.target.naturalWidth, h = e.target.naturalHeight
    const b = Math.max(V / w, V / h)
    setNat({ w, h })
    setPos({ x: (V - w * b) / 2, y: (V - h * b) / 2 })
  }

  function changeZoom(z) {
    if (!nat) return
    const nw = nat.w * base * z, nh = nat.h * base * z
    const cx = (V / 2 - pos.x) / dw, cy = (V / 2 - pos.y) / dh // keep the centre point fixed
    setZoom(z)
    setPos(fit(V / 2 - cx * nw, V / 2 - cy * nh, nw, nh))
  }

  const down = (e) => { e.currentTarget.setPointerCapture(e.pointerId); drag.current = { px: e.clientX, py: e.clientY, x: pos.x, y: pos.y } }
  const move = (e) => { const d = drag.current; if (d) setPos(fit(d.x + e.clientX - d.px, d.y + e.clientY - d.py)) }
  const up = () => { drag.current = null }
  const keys = (e) => {
    const s = 12, m = { ArrowLeft: [s, 0], ArrowRight: [-s, 0], ArrowUp: [0, s], ArrowDown: [0, -s] }[e.key]
    if (m) { e.preventDefault(); setPos(fit(pos.x + m[0], pos.y + m[1])) }
  }

  function save() {
    const img = imgRef.current
    if (!img || !nat) return
    const scale = base * zoom
    const c = document.createElement('canvas')
    c.width = c.height = OUT
    const g = c.getContext('2d')
    g.fillStyle = '#fff'; g.fillRect(0, 0, OUT, OUT)
    g.drawImage(img, -pos.x / scale, -pos.y / scale, V / scale, V / scale, 0, 0, OUT, OUT)
    c.toBlob((b) => b && onDone(b), 'image/jpeg', 0.9)
  }

  return (
    <div className="crop-back" role="dialog" aria-modal="true" aria-label="Edit photo">
      <div className="crop-box card">
        <h3 style={{ margin: '0 0 4px' }}>Edit photo</h3>
        <p className="muted small" style={{ margin: '0 0 12px' }}>Drag to reposition. Use the slider to zoom.</p>
        <div className="crop-view" style={{ width: V, height: V }} tabIndex={0} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onKeyDown={keys} aria-label="Photo crop area. Use arrow keys to move.">
          {failed && <p className="small" style={{ color: '#fff', padding: 16, margin: 0 }}>Could not open this image. Please choose another photo.</p>}
          {url && <img ref={imgRef} src={url} alt="" draggable={false} onLoad={onLoad} onError={() => setFailed(true)} style={{ width: dw, height: dh, transform: `translate(${pos.x}px, ${pos.y}px)`, visibility: nat ? 'visible' : 'hidden' }} />}
          <div className="crop-mask" aria-hidden="true" />
        </div>
        <label className="crop-zoom">Zoom
          <input type="range" min="1" max="3" step="0.01" value={zoom} onChange={(e) => changeZoom(Number(e.target.value))} aria-label="Zoom" />
        </label>
        <div className="row nogrow" style={{ marginTop: 12, justifyContent: 'flex-end' }}>
          <button type="button" className="btn secondary" onClick={onCancel} disabled={busy}>Cancel</button>
          <button type="button" className="btn" onClick={save} disabled={busy || !nat}>{busy ? 'Saving…' : 'Save photo'}</button>
        </div>
      </div>
    </div>
  )
}
