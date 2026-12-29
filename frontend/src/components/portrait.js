import { LipsyncEn } from '@met4citizen/talkinghead/modules/lipsync-en.mjs'

const shapes = { PP:0, FF:1, TH:1, DD:1, kk:1, CH:3, SS:5, nn:1, RR:3, aa:2, E:5, I:1, O:3, U:3, sil:0 }
const letters = { A:'ay', C:'see', H:'aitch', I:'eye', L:'el', M:'em', P:'pee', Q:'cue', R:'ar', S:'ess', T:'tee', U:'you', X:'ex' }

export function portrait(container) {
  const canvas = document.createElement('canvas')
  canvas.width = 341
  canvas.height = 768
  canvas.style.cssText = 'width:100%;height:100%;object-fit:contain;display:block'
  const ctx = canvas.getContext('2d')
  const image = new Image()
  image.src = '/evaluator-gestures.png'
  const expressions = new Image()
  expressions.src = '/evaluator-expressions.png'
  const features = []
  // Register each expression at the eyes and upper lip. Feather the edges into the fixed head.
  function feature(id, eyes) {
    const tile = document.createElement('canvas')
    const w = tile.width = eyes ? 58 : 40
    const h = tile.height = eyes ? 30 : 26
    const layer = tile.getContext('2d')
    const size = expressions.naturalWidth/3
    const x = (id%3)*size + (eyes ? 224 : 230)
    const y = Math.floor(id/3)*size + (eyes ? 152 : [228,231,231,233,235,235,232][id])
    layer.drawImage(expressions,x-w/0.8,y-h/0.8,w/0.4,h/0.4,0,0,w,h)
    layer.globalCompositeOperation = 'destination-in'
    layer.scale(w/2,h/2)
    const mask = layer.createRadialGradient(1,1,0.69,1,1,1)
    mask.addColorStop(0,'white')
    mask.addColorStop(1,'transparent')
    layer.fillStyle = mask
    layer.fillRect(0,0,2,2)
    return tile
  }
  function paint(tile, x, y, opacity) {
    if (!opacity) return
    ctx.globalAlpha = Math.min(1,opacity)
    ctx.drawImage(tile,x-tile.width/2,y-tile.height/2)
  }
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
  const poses = new Image()
  poses.src = '/evaluator-reporter.png'
  // Use one head for every stance. Fade into the moving shoulders below the chin.
  const head = document.createElement('canvas')
  head.width = canvas.width
  head.height = 181
  function prepareHead() {
    const layer = head.getContext('2d')
    layer.drawImage(image,0,0,image.naturalWidth/3,image.naturalHeight/2,0,0,canvas.width,canvas.height)
    const fade = layer.createLinearGradient(0,127,0,head.height)
    fade.addColorStop(0,'white')
    fade.addColorStop(1,'transparent')
    layer.globalCompositeOperation = 'destination-in'
    layer.fillStyle = fade
    layer.fillRect(0,0,head.width,head.height)
  }
  // Short steps only. Keep the supporting foot planted through each explanation.
  let stance = 0, lastStance = 0, stepAt = -Infinity
  function drawStance(now, speaking) {
    const age = now - gestureAt
    const moving = speaking && !reduced.matches && age > 150 && age < 2780
    const next = moving ? (cycle % 2 === 0 ? 3 : 4) : 0
    if (next !== stance) {
      lastStance = stance
      stance = next
      stepAt = now
    }
    const t = Math.min(1,(now-stepAt)/155)
    if (t < 1) draw(lastStance,1,poses)
    draw(stance,t*t*(3-2*t),poses)
  }
  const gestures = [[1,3,1],[1,4,5,4,1],[1,3,2,3,1],[1,4,1]]
  let gestureAt = -Infinity, cycle = -1, pose = 0, from = 0, changeAt = 0
  function gesture(now) {
    if (now - gestureAt < 3300 + (cycle % 3)*490) return
    gestureAt = now
    cycle = (cycle + 1) % gestures.length
  }
  function drawBody(now) {
    const age = now - gestureAt
    const speaking = source || (utterance && now - wordStart < 800)
    const sequence = gestures[cycle]
    let target = 0
    if (sequence && speaking && !reduced.matches && age < 2020) {
      // Brief transitions around a longer held gesture, then relax.
      const i = age < 960 ? Math.floor(age/165) : Math.ceil((2020-age)/180)-1
      target = sequence[Math.min(Math.max(0,i), Math.floor(sequence.length/2))]
    }
    if (target !== pose) {
      from = pose
      pose = target
      changeAt = now
    }
    const phase = Math.min(1,(now-changeAt)/145)
    const mix = phase*phase*(3-2*phase)
    drawStance(now, source || (utterance && now - wordStart < 1200))
    ctx.save()
    ctx.beginPath()
    ctx.rect(0,0,341,375)
    ctx.clip()
    if (mix < 1) draw(from,1,poses)
    draw(pose,mix,poses)
    ctx.restore()
    ctx.globalAlpha = 1
    ctx.drawImage(head,0,0)
  }
  const audioCtx = new AudioContext()
  const lips = new LipsyncEn()
  const synth = window.speechSynthesis
  let utterance, wordStart
  let source, frame, start, cues = [], index = 0, current = 0, previous = 0
  let changed = -Infinity, blink = -Infinity, blinkDue = performance.now() + 3000
  let focus = 0, emphasis = -Infinity, lastPaint = 0
  function expression(text) {
    if (/\?|^Question |right answer|For example/i.test(text)) emphasis = performance.now()
  }
  let pace = 1, blendTime = 70
  function draw(id, opacity, sheet = image) {
    const w = image.naturalWidth / 3
    const h = image.naturalHeight / 2
    ctx.globalAlpha = opacity
    ctx.drawImage(sheet, (id % 3)*w, Math.floor(id/3)*h, w,h, 0,0,canvas.width,canvas.height)
  }
  function render(now) {
    const ms = utterance ? performance.now() - wordStart :
      (audioCtx.currentTime - start - (audioCtx.outputLatency || 0))*1000 + 18
    while (index < cues.length && ms >= cues[index].end) index++
    const cue = cues[index]
    const next = cue && ms >= cue.begin ? cue.id : 0
    // Skip fleeting intermediate shapes without delaying the audio timeline.
    const resting = !cue || ms < cue.begin || (next === 0 && cue.end - cue.begin >= 100)
    if (next !== current && (resting || now - changed >= 90)) {
      previous = current
      current = next
      changed = now
      blendTime = resting ? 85 : 70
    }
    const mix = Math.min(1,(now-changed)/blendTime)
    ctx.save()

    if (source && cue && ms >= cue.begin) gesture(now)
    drawBody(now)
    const talking = !!(source || utterance)
    const dt = Math.max(0, Math.min(80, now-lastPaint))
    lastPaint = now
    focus += ((talking ? 1 : 0)-focus)*(1-Math.exp(-dt/(talking ? 240 : 500)))
    const emphasisAge = now-emphasis
    const lift = reduced.matches || !talking || emphasisAge < 0 || emphasisAge > 1450
      ? 0 : 0.48*Math.sin(Math.PI*emphasisAge/1450)**2
    paint(features[1].eyes,171,73,focus)
    paint(features[2].eyes,171,73,lift)
    // Blend through a relaxed mouth during pauses instead of flashing a smile between words.
    const lipsFor = [1,3,4,5,1,6]
    const smooth = mix*mix*(3-2*mix)
    paint(features[lipsFor[previous]].mouth,175,103,focus*(current ? 1 : 1-smooth))
    paint(features[lipsFor[current]].mouth,175,103,Math.max(focus,current ? 1 : 0)*smooth)
    // Prefer breaks in speech, but allow a blink during a long uninterrupted sentence.
    const quiet = !cue || ms < cue.begin
    if (now >= blinkDue && (quiet || (now > blinkDue + 1700 && next !== 2))) {
      blink = now
      blinkDue = now + 3300 + Math.random()*1800
    }
    const elapsed = now - blink
    if (elapsed >= 0 && elapsed < 215) {
      const closure = Math.min(1,elapsed/80,(215-elapsed)/120)
      paint(features[8].eyes,171,73,Math.min(1,closure*2))
      paint(features[7].eyes,171,73,Math.max(0,closure*2-1))
    }
    ctx.restore()
    frame = requestAnimationFrame(render)
  }
  const pending = new Set()
  let tail = 0
  let drained = null
  function onDrained(callback) {
    if (!pending.size) callback()
    else drained = callback
  }
  function streamAudio({payload, sampleRate}) {
    const pcm = new Int16Array(Uint8Array.from(atob(payload), c => c.charCodeAt(0)).buffer)
    const buffer = audioCtx.createBuffer(1, pcm.length, sampleRate)
    const samples = buffer.getChannelData(0)
    for (let i=0; i<pcm.length; i++) samples[i] = pcm[i] / 32768
    const node = audioCtx.createBufferSource()
    node.buffer = buffer
    node.connect(audioCtx.destination)
    if (!pending.size) {
      start = tail = audioCtx.currentTime + 0.06
      cues = []
      index = 0
    }
    tail = Math.max(tail, audioCtx.currentTime)
    const step = Math.round(sampleRate * 0.07)
    for (let i=0; i<samples.length; i+=step) {
      let power = 0
      const limit = Math.min(samples.length, i+step)
      for (let j=i; j<limit; j++) power += samples[j] ** 2
      const level = Math.sqrt(power / (limit-i))
      const begin = (tail-start+i/sampleRate)*1000
      cues.push({begin, end:begin+(limit-i)*1000/sampleRate, id:level < .012 ? 0 : level < .055 ? 1 : 2})
    }
    pending.add(node)
    source = node
    node.onended = () => {
      pending.delete(node)
      node.disconnect()
      if (!pending.size) {
        source = null
        const callback = drained
        drained = null
        callback?.()
      }
    }
    node.start(tail)
    tail += buffer.duration
  }
  function stopSpeaking() {
    for (const node of pending) {
      node.onended = null
      node.stop()
      node.disconnect()
    }
    if (pending.size) source = null
    pending.clear()
    drained = null
    if (utterance) {
      utterance.onboundary = utterance.onend = utterance.onerror = null
      utterance = null
      synth.cancel()
    }
    if (source) {
      source.onended = null
      source.stop()
      source.disconnect()
      source = null
    }
    cues = []
    index = 0
  }
  function addWord(word, offset, duration) {
    const token = word.replace(/[.,!?;:]+$/, '')
    const spoken = lips.preProcessText(Object.hasOwn(letters, token) ? letters[token] : token)
    const {visemes, times, durations} = lips.wordsToVisemes(spoken)
    const units = times.at(-1) + durations.at(-1) || 1
    const estimate = Math.min(1600, 75 + units*72)
    const span = duration ?? estimate*pace
    visemes.forEach((v,j) => {
      const begin = offset + times[j]*span/units
      const end = begin + durations[j]*span/units
      const id = shapes[v] ?? 1
      const last = cues.at(-1)
      if (last?.id === id && Math.abs(last.end - begin) < 1) last.end = end
      else cues.push({begin, end, id})
    })
    if (!visemes.length && /\w/.test(word)) cues.push({begin:offset,end:offset+span,id:1})
    return estimate
  }
  function localVoice() {
    const voices = synth?.getVoices().filter(v => v.localService && /^en/i.test(v.lang)) || []
    return voices.find(v => /Heera/i.test(v.name)) ||
      voices.find(v => /Zira|Samantha|Veena|Victoria|Karen|Moira|Hazel|female/i.test(v.name))
  }
  function speakLocal(text, voice, done, fail) {
    stopSpeaking()
    const spoken = text.replace(/%/g,' percent')
      .replace(/\b(HTTP|HTTPS|HTML|CSS|API|SQL|URL|UI|UX)(s?)\b/g,
        (_, term, suffix) => term.split('').join(' ') + suffix)
    const u = new SpeechSynthesisUtterance(spoken)
    expression(text)
    utterance = u
    u.voice = voice
    u.lang = voice.lang
    u.rate = 0.94
    let lastWord
    // Browsers without word events use the estimated timeline until the voice reports a boundary.
    u.onstart = () => {
      if (utterance !== u || lastWord) return
      wordStart = performance.now()
      let offset = 0
      for (const word of spoken.split(/\s+/)) {
        offset += addWord(word, offset)*pace
        if (/[.,!?;:]$/.test(word)) offset += 220
      }
    }
    u.onboundary = event => {
      if (event.name !== 'word' || utterance !== u) return
      const tail = u.text.slice(event.charIndex)
      const word = event.charLength > 0 ? tail.slice(0,event.charLength) : tail.match(/^\S+/)?.[0]
      if (!word) return
      const now = performance.now()
      if (lastWord && !lastWord.pause) {
        const interval = now - wordStart
        if (interval > 75 && interval < 950) {
          pace = pace*0.8 + 0.2*Math.max(0.65, Math.min(1.45,interval/lastWord.estimate))
        }
      }
      cues = []
      index = 0
      wordStart = now
      gesture(wordStart)
      lastWord = {estimate:addWord(word, 0), pause:/[.,!?;:]$/.test(word) || /^[.,!?;:]/.test(tail.slice(word.length))}
    }
    u.onend = () => {
      if (utterance !== u) return
      utterance = null
      cues = []
      done()
    }
    u.onerror = e => {
      if (utterance !== u) return
      utterance = null
      cues = []
      fail(e.error)
    }
    synth.speak(u)
  }
  function speak({audio, timeline, words, wtimes, wdurations}, done, text = words?.join(" ") || "") {
    expression(text)
    stopSpeaking()
    if (timeline) cues = timeline
    else words.forEach((word,i) => addWord(word, wtimes[i], wdurations[i]))
    source = audioCtx.createBufferSource()
    source.buffer = audio
    source.connect(audioCtx.destination)
    source.onended = () => { stopSpeaking(); done() }
    start = audioCtx.currentTime
    source.start(start)
  }
  return {
    audioCtx, streamAudio, onDrained, speak, stopSpeaking, localVoice, speakLocal,
    async load() {
      synth?.getVoices()
      await Promise.all([image.decode(), poses.decode(), expressions.decode()])
      for (let i=0;i<9;i++) features.push({ eyes:feature(i,true), mouth:i<7 ? feature(i,false) : null })
      prepareHead()
    },
    mount() { container.append(canvas); render(performance.now()) },
    dispose() { cancelAnimationFrame(frame); stopSpeaking(); audioCtx.close(); canvas.remove() }
  }
}


