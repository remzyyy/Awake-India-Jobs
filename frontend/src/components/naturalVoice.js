const loopback = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)
export const supportsNatural = loopback

function mouth(sound, previous) {
  if ('ˈˌː'.includes(sound)) return previous
  if ('^$ _.,!?;:pbm'.includes(sound)) return 0
  if ('uwʊoɔɒʃʒ'.includes(sound)) return 3
  if ('aɑæʌ'.includes(sound)) return 2
  if ('iszɪɛe'.includes(sound)) return 5
  return 1
}

export async function synthesizeLine(ctx, text, signal) {
  const response = await fetch('/api/assessments/voice', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({text}), signal
  })
  if (!response.ok) throw new Error('Local speech unavailable')
  const bytes = new Uint8Array(await response.arrayBuffer())
  const split = bytes.indexOf(10)
  const [rate, sounds] = JSON.parse(new TextDecoder().decode(bytes.subarray(0, split)))
  const pcm = new Int16Array(bytes.slice(split+1).buffer)
  const audio = ctx.createBuffer(1, pcm.length, rate)
  const channel = audio.getChannelData(0)
  for (let i=0; i<pcm.length; i++) channel[i] = pcm[i]/32768
  const timeline = []
  let time = 0
  for (const [sound, samples] of sounds) {
    const previous = timeline.at(-1)
    const id = mouth(sound, previous?.id ?? 0)
    const end = time + 1000*samples/rate
    if (previous?.id === id) previous.end = end
    else timeline.push({id, begin:time, end})
    time = end
  }
  return { audio, timeline }
}
