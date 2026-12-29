class VoiceInput extends AudioWorkletProcessor {
  constructor() {
    super()
    this.chunk = new Int16Array(640)
    this.index = 0
  }
  process(inputs) {
    for (const sample of inputs[0]?.[0] || []) {
      this.chunk[this.index++] = Math.max(-32768, Math.min(32767, Math.round(sample * 32768)))
      if (this.index === this.chunk.length) {
        this.port.postMessage(this.chunk.buffer, [this.chunk.buffer])
        this.chunk = new Int16Array(640)
        this.index = 0
      }
    }
    return true
  }
}
registerProcessor('voice-input', VoiceInput)
