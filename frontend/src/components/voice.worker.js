
let voice
async function loadVoice(KokoroTTS) {
  const model = 'onnx-community/Kokoro-82M-v1.0-ONNX'
  // Seed the two library caches with same-origin assets before inference.
  if (self.caches) {
    for (const file of ['config.json','tokenizer_config.json','tokenizer.json','voices/af_heart.bin','onnx/model_quantized.onnx']) {
      const cache = await caches.open(file.startsWith('voices/') ? 'kokoro-voices' : 'transformers-cache')
      const key = 'https://huggingface.co/' + model + '/resolve/main/' + file
      if (!await cache.match(key)) {
        const response = await fetch('/kokoro/' + file.replace('onnx/', ''))
        if (response.ok && !response.headers.get('content-type')?.includes('text/html')) await cache.put(key, response)
      }
    }
  }
  return KokoroTTS.from_pretrained(model, { dtype:'q8', device:'wasm' })
}

async function narrate(text) {

  const { KokoroTTS, env } = await import('kokoro-js')
  env.wasmPaths = location.origin + '/kokoro/'
  voice ??= loadVoice(KokoroTTS)
    .catch(error => { voice = null; throw error })
  return (await voice).generate(text, { voice:'af_heart' })
}

self.onmessage = async ({ data }) => {
  try {
    for (const sentence of data) {
      const clip = await narrate(sentence)
      const samples = new Float32Array(clip.audio)
      self.postMessage({ samples, rate:clip.sampling_rate }, [samples.buffer])
    }
  } catch (error) {
    self.postMessage({ error:String(error.stack || error) })
  }
}

