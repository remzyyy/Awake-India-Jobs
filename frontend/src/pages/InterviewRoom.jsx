import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, useAuth } from '../api'
import { Skeleton } from '../components/ui'

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const old = document.querySelector(`script[data-jitsi="${src}"]`)
    if (old) return window.JitsiMeetExternalAPI ? resolve() : old.addEventListener('load', resolve)
    const s = document.createElement('script')
    s.src = src; s.async = true; s.dataset.jitsi = src
    s.onload = resolve
    s.onerror = () => reject(new Error('Could not load the video service. Check your internet connection, or ask the interviewer for a meeting link.'))
    document.body.appendChild(s)
  })
}

/** The interview video room, inside this website. Only the candidate and recruiter of the interview can open it, around the interview time. */
export default function InterviewRoom() {
  const { id } = useParams()
  const nav = useNavigate()
  const { user } = useAuth()
  const box = useRef()
  const apiRef = useRef(null)
  const [state, setState] = useState({ loading: true, error: '', cfg: null })
  const [live, setLive] = useState(false)

  useEffect(() => {
    let dead = false
    api(`/interviews/${id}/room`)
      .then((cfg) => !dead && setState({ loading: false, error: '', cfg }))
      .catch((e) => !dead && setState({ loading: false, error: e.message, cfg: null }))
    return () => { dead = true }
  }, [id])

  useEffect(() => {
    const cfg = state.cfg
    if (!cfg || !box.current) return
    let dead = false
    loadScript(`https://${cfg.domain}/external_api.js`).then(() => {
      if (dead || !window.JitsiMeetExternalAPI) return
      const j = new window.JitsiMeetExternalAPI(cfg.domain, {
        roomName: cfg.room, parentNode: box.current, width: '100%', height: '100%', jwt: cfg.jwt || undefined,
        userInfo: { displayName: cfg.display_name, email: user?.email },
        configOverwrite: { subject: cfg.subject, prejoinPageEnabled: true, disableDeepLinking: true, startWithAudioMuted: false, enableWelcomePage: false, enableClosePage: false },
        interfaceConfigOverwrite: { MOBILE_APP_PROMO: false, SHOW_JITSI_WATERMARK: false },
      })
      apiRef.current = j
      setLive(true)
      j.addListener('readyToClose', () => nav('/interviews'))
    }).catch((e) => !dead && setState((s) => ({ ...s, error: e.message, cfg: null })))
    return () => { dead = true; try { apiRef.current?.dispose() } catch { /* already closed */ } apiRef.current = null }
  }, [state.cfg, nav, user])

  const back = user?.role === 'recruiter' ? '/recruiter/interviews' : '/interviews'
  if (state.loading) return <Skeleton h={300} n={1} />
  if (state.error) {
    return (
      <div className="card" style={{ maxWidth: 560, margin: '30px auto', textAlign: 'center' }}>
        <div style={{ fontSize: '2rem' }} aria-hidden="true">🎥</div>
        <h2>The interview room is not open</h2>
        <p className="muted">{state.error}</p>
        <Link className="btn" to={back}>Back to interviews</Link>
      </div>
    )
  }
  return (
    <div>
      <div className="spread" style={{ marginBottom: 8 }}>
        <div><strong>{state.cfg.subject}</strong><div className="small muted">You are in as {state.cfg.display_name}{state.cfg.moderator ? ' (interviewer)' : ''}. Allow camera and microphone when your browser asks.</div></div>
        <Link className="btn secondary sm" to={back}>Leave</Link>
      </div>
      {state.cfg.demo_server && <div className="alert warn small">Demo video server: calls can end after about 5 minutes. Set <code>JITSI_DOMAIN</code> to your own Jitsi server for real interviews.</div>}
      <div ref={box} className="room" aria-label="Video interview">{!live && <div className="room-wait">Connecting to the video room…</div>}</div>
    </div>
  )
}
