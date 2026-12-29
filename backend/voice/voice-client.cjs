'use strict';
const { EventEmitter } = require('node:events');
const { randomUUID } = require('node:crypto');
const { WebSocket } = require('ws');

// Use this from the OTHER SITE'S BACKEND, not browser JavaScript.
class VoiceSession extends EventEmitter {
  constructor({ url = process.env.VOICE_SERVER_URL, token = process.env.VOICE_BRIDGE_TOKEN } = {}) {
    super();
    if (!url || !token) throw new Error('VOICE_SERVER_URL and VOICE_BRIDGE_TOKEN are required');
    const parsed = new URL(url);
    if (!['ws:', 'wss:'].includes(parsed.protocol)) throw new Error('A WebSocket URL is required');
    if (parsed.protocol === 'ws:' && !['localhost', '127.0.0.1', 'voice'].includes(parsed.hostname)) {
      throw new Error('Use wss:// for a public voice endpoint');
    }
    this.callId = randomUUID();
    this.ws = new WebSocket(url, {
      headers: { Authorization: `Bearer ${token}` },
      handshakeTimeout: 15000,
      maxPayload: 1024 * 1024,
    });
    this.ready = new Promise((resolve, reject) => {
      this.ws.once('open', () => {
        this.ws.send(JSON.stringify({ event: 'start', start: { callId: this.callId } }));
        resolve(); // Transport open; audio may arrive while Gemini finishes setup.
      });
      this.ws.once('error', reject);
      this.ws.once('close', () => reject(new Error('Voice transport closed before opening')));
    });
    this.ws.on('error', () => this.emit('failure', new Error('Voice transport error')));
    this.ws.on('close', (code) => this.emit('closed', { code }));
    this.ws.on('message', raw => {
      let message;
      try { message = JSON.parse(raw.toString()); } catch { return; }
      if (message.event === 'playAudio' && message.media?.payload) {
        this.emit('audio', {
          pcm: Buffer.from(message.media.payload, 'base64'),
          sampleRate: message.media.sampleRate || 8000,
          channels: 1,
          encoding: 'pcm16le',
        });
      } else if (message.event === 'clearAudio') {
        this.emit('clear'); // Cancel all scheduled playback immediately.
      } else if (message.event === 'hangup') {
        this.emit('hangup', { reason: message.reason || 'ended' });
        this.ws.close();
      }
    });
  }

  sendAudio(pcm, sampleRate = 16000) {
    if (this.ws.readyState !== WebSocket.OPEN) throw new Error('Wait for session.ready before sending audio');
    if (![8000, 16000].includes(sampleRate)) throw new Error('Input must be 8 kHz or 16 kHz PCM16LE mono');
    if (!Buffer.isBuffer(pcm) || pcm.length % 2 || !pcm.length) throw new Error('An even-sized PCM16 Buffer is required');
    if (pcm.length > sampleRate * 2 / 10) throw new Error('Send at most 100 ms per audio frame');
    if (this.ws.bufferedAmount > 128000) throw new Error('Audio upload is congested; stop the session and report the error');
    this.ws.send(JSON.stringify({
      event: 'media', callId: this.callId,
      media: { sampleRate, payload: pcm.toString('base64') },
    }));
  }

  stop(reason = 'site_session_ended') {
    if (this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ event: 'stop', reason, callId: this.callId }));
      this.ws.close(1000, 'Session ended');
    } else if (this.ws.readyState === WebSocket.CONNECTING) {
      this.ws.terminate();
    }
  }
}

module.exports = { VoiceSession };
