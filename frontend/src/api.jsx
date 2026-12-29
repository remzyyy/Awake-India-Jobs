import { createContext, useContext, useEffect, useState, useCallback } from 'react'

const BASE = '/api'
export const getToken = () => localStorage.getItem('token')

export async function api(path, { method = 'GET', body, form, blob } = {}) {
  const headers = {}
  const t = getToken()
  if (t) headers.Authorization = 'Bearer ' + t
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try { res = await fetch(BASE + path, { method, headers, body: payload }) }
  catch { throw new Error('Cannot reach the server. Check your connection and try again.') }
  if (res.status === 401 && t && getToken() === t && !path.startsWith('/auth/')) { localStorage.removeItem('token'); window.dispatchEvent(new Event('auth-expired')) }
  if (!res.ok) {
    let msg = 'Request failed'
    try { const j = await res.json(); msg = typeof j.detail === 'string' ? j.detail : msg } catch { /* ignore */ }
    const err = new Error(msg); err.status = res.status
    throw err
  }
  if (blob) return res.blob()
  return res.json()
}

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const load = useCallback(async () => {
    const token = getToken()
    if (!token) { setUser(null); setReady(true); return }
    try {
      const current = await api('/auth/me')
      if (getToken() === token) setUser(current)
    } catch (err) {
      if (getToken() === token) {
        if (err.status === 401) localStorage.removeItem('token')
        setUser(null)
      }
    }
    setReady(true)
  }, [])
  useEffect(() => { load(); const f = () => setUser(null); window.addEventListener('auth-expired', f); return () => window.removeEventListener('auth-expired', f) }, [load])
  const signIn = (s) => { localStorage.setItem('token', s.token); setUser(s.user) }
  const signOut = async ({ deleted = false } = {}) => {
    const token = getToken()
    if (token && !deleted) {
      try { await api('/auth/logout', {method:'POST'}) }
      catch (err) {
        if (err.status !== 401) {
          toast('Sign out failed. Check your connection and try again.')
          return false
        }
      }
    }
    if (getToken() !== token) return false
    localStorage.removeItem('token')
    setUser(null)
    return true
  }
  return <AuthCtx.Provider value={{ user, ready, signIn, signOut, reload: load }}>{children}</AuthCtx.Provider>
}

export function useFetch(path, deps = []) {
  // The result is tied to the path it came from, so a new path never shows the previous path's data for a moment.
  const [state, set] = useState({ key: null, data: null, error: '' })
  const [n, setN] = useState(0)
  useEffect(() => {
    let live = true
    api(path).then((data) => live && set({ key: path, data, error: '' })).catch((e) => live && set({ key: path, data: null, error: e.message }))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, n, ...deps])
  const fresh = state.key === path
  return { data: fresh ? state.data : null, previous: state.data, error: fresh ? state.error : '', loading: !fresh, reload: () => setN((x) => x + 1) }
}
let toastFn = () => {}
export const toast = (m) => toastFn(m)
export function ToastHost() {
  const [m, setM] = useState('')
  useEffect(() => { toastFn = (x) => { setM(x); setTimeout(() => setM(''), 2800) } }, [])
  return m ? <div className="toast" role="status">{m}</div> : null
}
