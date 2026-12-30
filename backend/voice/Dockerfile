FROM node:22-alpine
WORKDIR /voice
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund
COPY languages.json voice-server.cjs ./
USER node
CMD ["sh", "-c", "if [ -z \"$GEMINI_API_KEY\" ] || [ -z \"$VOICE_BRIDGE_TOKEN\" ]; then echo 'Voice disabled: configure backend/voice/.env'; exit 0; fi; exec node voice-server.cjs"]
