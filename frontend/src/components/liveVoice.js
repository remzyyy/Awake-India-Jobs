import { getToken } from '../api'

export function liveVoice(head, review, language, update, finish, mode = 'conversation') {
  const narration = mode === 'interview' || mode === 'feedback'
  let received = false
  let socket, mic, stream, input, closed = false, timer
  function close(message) {
    if (closed) return
    closed = true
    clearTimeout(timer)
    window.removeEventListener('pagehide', leave)
    stream?.getTracks().forEach(track => track.stop())
    input?.disconnect()
    mic?.close()
    socket?.close()
    head.stopSpeaking()
    if (message) finish(message)
  }
  const leave = () => close('Call ended')
  window.addEventListener('pagehide', leave)
  async function start() {
    if (!narration && (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode))
      return close('Microphone needs HTTPS or localhost and a supported browser.')
    if (mode === 'feedback') timer = setTimeout(() => close('Tap Resume feedback to enable audio.'), 2000)
    await head.audioCtx.resume()
    clearTimeout(timer)
    if (closed) return
    socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/api/voice/live')
    timer = setTimeout(() => close('Voice server unavailable. Please try again later.'), 15000)
    socket.onopen = () => socket.send(JSON.stringify({token: getToken(), review, language, mode}))
    socket.onclose = e => close(e.code === 4404 ? 'Gemini is not configured. Please try again later.' :
      e.code === 1008 ? 'Sign in as a student and close any other voice call.' :
      e.code === 1000 ? 'Call ended' : 'Voice unavailable. Please try again later.')
    socket.onmessage = async e => {
      if (closed) return
      try {
        const msg = JSON.parse(e.data)
        if (msg.event === 'clearAudio') head.stopSpeaking()
        if (msg.event === 'playAudio') {
          head.streamAudio(msg.media)
          if (!received && mode === 'feedback') update('Speaking')
          received = true
          if (narration) {
            clearTimeout(timer)
            timer = setTimeout(() => close('Audio timed out.'), 30000)
          }
        }
        if (narration) {
          if (msg.event === 'turnComplete') {
            clearTimeout(timer)
            if (!received) return close('No speech audio received.')
            head.onDrained(() => close('spoken'))
          }
          return
        }
        if (msg.event !== 'connected') return
        clearTimeout(timer)
        update('Allow microphone access')
        stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}})
        if (closed) return stream.getTracks().forEach(track => track.stop())
        mic = new AudioContext({sampleRate:16000})
        await mic.resume()
        if (closed) return
        await mic.audioWorklet.addModule('/voice-input.js')
        if (closed) return
        input = new AudioWorkletNode(mic, 'voice-input')
        input.port.onmessage = ({data}) => {
          if (socket.readyState === 1 && socket.bufferedAmount < 32000) socket.send(data)
        }
        mic.createMediaStreamSource(stream).connect(input)
        input.connect(mic.destination)
        stream.getAudioTracks()[0].onended = leave
        update('Live - mic on')
      } catch { close('Audio unavailable. Check microphone permission.') }
    }
  }
  start().catch(() => close('Could not start voice. Please try again later.'))
  return () => close()
}
