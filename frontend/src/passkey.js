// Passkey (WebAuthn) helpers: fingerprint, face or device PIN. The browser and device do the biometric check.
import { api } from './api'

const toBuf = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0)).buffer
const toB64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')

export const passkeySupported = () => typeof window !== 'undefined' && !!window.PublicKeyCredential && !!navigator.credentials

function credJSON(c) {
  const r = c.response
  const response = { clientDataJSON: toB64u(r.clientDataJSON) }
  if (r.attestationObject) {
    response.attestationObject = toB64u(r.attestationObject)
    if (r.getTransports) response.transports = r.getTransports()
  }
  if (r.authenticatorData) response.authenticatorData = toB64u(r.authenticatorData)
  if (r.signature) response.signature = toB64u(r.signature)
  if (r.userHandle) response.userHandle = toB64u(r.userHandle)
  return { id: c.id, rawId: toB64u(c.rawId), type: c.type, response, authenticatorAttachment: c.authenticatorAttachment || undefined,
    clientExtensionResults: c.getClientExtensionResults ? c.getClientExtensionResults() : {} }
}

// Remembers that this browser has a passkey saved, so the login page only offers the button where it can work.
const FLAG = 'passkey-on-device'
export const hasDevicePasskey = () => localStorage.getItem(FLAG) === '1'
export const forgetDevicePasskey = () => localStorage.removeItem(FLAG)

function friendly(e) {
  if (e?.name === 'NotAllowedError' || e?.name === 'AbortError') { const x = new Error(''); x.cancelled = true; return x }
  if (e?.name === 'InvalidStateError') return new Error('This device already has a passkey for your account.')
  if (e?.name === 'SecurityError') return new Error('Passkeys need the site to open on its own address (localhost or HTTPS).')
  return e
}

export function deviceName() {
  const ua = navigator.userAgent
  const os = /Android/.test(ua) ? 'Android' : /iPhone|iPad/.test(ua) ? 'iPhone' : /Windows/.test(ua) ? 'Windows' : /Mac/.test(ua) ? 'Mac' : /Linux/.test(ua) ? 'Linux' : 'Device'
  const br = /Edg\//.test(ua) ? 'Edge' : /Chrome\//.test(ua) ? 'Chrome' : /Firefox\//.test(ua) ? 'Firefox' : /Safari\//.test(ua) ? 'Safari' : 'Browser'
  return `${os} · ${br}`
}

export async function addPasskey(name = deviceName()) {
  if (location.hostname !== 'localhost' && location.protocol !== 'https:') throw new Error(`Passkeys work only on https:// or http://localhost. Open the site at http://localhost:${location.port} instead of ${location.host}.`)
  // With Windows Hello (or Touch ID etc.) use this device directly. Without it, let the user pick a phone (QR code) or a security key.
  let hasPlatform = false
  try { hasPlatform = await window.PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable() } catch { /* treat as no */ }
  const o = await api('/auth/passkey/register/options', { method: 'POST' })
  const publicKey = { ...o, hints: hasPlatform ? ['client-device'] : ['hybrid', 'security-key'], challenge: toBuf(o.challenge), user: { ...o.user, id: toBuf(o.user.id) },
    excludeCredentials: (o.excludeCredentials || []).map((c) => ({ ...c, id: toBuf(c.id) })) }
  let cred
  try { cred = await navigator.credentials.create({ publicKey }) } catch (e) {
    // when adding, a "not allowed" is not always the user closing the popup: say what to check instead of failing silently
    if (e?.name === 'NotAllowedError') throw new Error('The passkey was not saved. If you closed the fingerprint / PIN window, just try again. If no window appeared or it closed by itself, choose your phone (scan the QR code) or set up Windows Hello (Settings → Accounts → Sign-in options), then try again.')
    throw friendly(e)
  }
  const saved = await api('/auth/passkey/register/verify', { method: 'POST', body: { credential: credJSON(cred), name } })
  localStorage.setItem(FLAG, '1')
  return saved
}

export async function loginWithPasskey() {
  const o = await api('/auth/passkey/login/options', { method: 'POST' })
  const publicKey = { ...o, challenge: toBuf(o.challenge), allowCredentials: (o.allowCredentials || []).map((c) => ({ ...c, id: toBuf(c.id) })) }
  let cred
  try { cred = await navigator.credentials.get({ publicKey }) } catch (e) { throw friendly(e) }
  try {
    return await api('/auth/passkey/login/verify', { method: 'POST', body: { credential: credJSON(cred) } })
  } catch (e) {
    if (e.status === 401 && /not registered/i.test(e.message)) {
      // tell the browser this passkey is stale so it stops offering it (Chrome/Edge support this; others ignore)
      try { await window.PublicKeyCredential?.signalUnknownCredential?.({ rpId: o.rpId, credentialId: cred.id }) } catch { /* ignore */ }
      forgetDevicePasskey()
      const x = new Error(''); x.notRegistered = true; throw x
    }
    throw e
  }
}
