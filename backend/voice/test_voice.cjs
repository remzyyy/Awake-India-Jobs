'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const Module = require('node:module');

process.env.GEMINI_API_KEY = 'test-key';
process.env.VOICE_BRIDGE_TOKEN = 'test-token';
const connections = [];
class FakeSocket extends EventEmitter {
  static OPEN = 1;
  static CONNECTING = 0;
  constructor() {
    super(); this.readyState = 0; this.bufferedAmount = 0; this.sent = [];
    connections.push(this);
    queueMicrotask(() => { this.readyState = 1; this.emit('open'); });
  }
  send(raw) {
    const msg = JSON.parse(raw); this.sent.push(msg);
    if (msg.setup) queueMicrotask(() => this.emit('message', JSON.stringify({ setupComplete: {} })));
  }
  close() { this.readyState = 3; this.emit('close', 1000, Buffer.alloc(0)); }
  terminate() { this.close(); }
}
const load = Module._load;
Module._load = function(name, ...args) {
  if (name === 'ws') return { WebSocket: FakeSocket, WebSocketServer: class extends EventEmitter {} };
  return load.call(this, name, ...args);
};
let handleCall;
try { ({ handleCall } = require('./voice-server.cjs')); } finally { Module._load = load; }

test('phone audio reaches Gemini through supported audio field, output returns to phone', async () => {
  const phone = new EventEmitter(); phone.readyState = 1; phone.bufferedAmount = 0;
  const received = []; phone.send = raw => received.push(JSON.parse(raw));
  phone.close = () => { phone.readyState = 3; phone.emit('close'); };
  handleCall(phone, {});
  phone.emit('message', JSON.stringify({ event: 'start', start: { callId: 'test' } }));
  phone.emit('message', JSON.stringify({ event: 'start', start: { callId: 'duplicate' } }));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(connections.length, 1);
  const gemini = connections[0];
  phone.emit('message', JSON.stringify({ event: 'media', media: { sampleRate: 8000, payload: Buffer.alloc(960).toString('base64') } }));
  const audio = gemini.sent.find(msg => msg.realtimeInput);
  assert.ok(audio.realtimeInput.audio);
  assert.equal(audio.realtimeInput.mediaChunks, undefined);
  assert.equal(Buffer.from(audio.realtimeInput.audio.data, 'base64').length, 1920);
  gemini.emit('message', JSON.stringify({ serverContent: { modelTurn: { parts: [{ inlineData: { mimeType: 'audio/pcm;rate=24000', data: Buffer.alloc(2880).toString('base64') } }] } } }));
  assert.ok(received.some(msg => msg.event === 'playAudio' && msg.media.sampleRate === 8000));
  gemini.emit('message', JSON.stringify({ serverContent: { interrupted: true } }));
  assert.ok(received.some(msg => msg.event === 'clearAudio'));
  phone.close();
  assert.equal(gemini.readyState, 3);
});
