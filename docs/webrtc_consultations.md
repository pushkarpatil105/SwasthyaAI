# WebRTC Audio/Video Consultation Infrastructure & Setup

## 1. Architecture

- **Media:** Peer-to-peer WebRTC (`RTCPeerConnection`) encrypted with DTLS-SRTP. Django never relays or stores audio/video streams.
- **Signaling:** Django Channels WebSocket (`WS /ws/consultations/<consultation_id>/call/?ticket=<uuid>`) backed by Redis (`CHANNEL_LAYERS`).
- **Metadata:** `CallSession` in Supabase PostgreSQL tracks `RINGING`, `CONNECTED`, `ENDED`, `MISSED`, and `FAILED` states (no SDP/ICE history stored).

## 2. Call Window

- Calls are allowed only for `ACCEPTED` consultations within:
  `[slot.start_time - CONSULTATION_CALL_EARLY_MINUTES, slot.end_time + CONSULTATION_CALL_GRACE_MINUTES]`
  (defaults: `15` minutes early, `30` minutes grace).
- Unanswered `RINGING` sessions older than `CALL_RING_TIMEOUT_SECONDS` (default `60`s) are marked `MISSED`.

### Declining a call

Both the incoming banner and the call page send `{"action":"reject"}` to
`POST /api/consultations/<consultation_id>/call/<session_id>/transition/`.
Only the recipient may decline a ringing call. The server records `ENDED` with
`end_reason="rejected"` and leaves the accepted appointment intact. After commit,
the caller receives `CALL_REJECT` in the call room and `call_declined` on their
private notification stream. While ringing, the UI also checks
`GET /api/consultations/<consultation_id>/call/sessions/?session_id=<session_id>`
every five seconds to recover missed events. Each attempt has its own session ID.

## 3. Environment Variables

- `REDIS_URL`: Redis connection URL for Django Channels (e.g. `redis://127.0.0.1:6379/0`).
- `WEBRTC_STUN_URLS`: Comma-separated STUN URLs (default `stun:stun.l.google.com:19302`).
- `WEBRTC_TURN_URLS`: Comma-separated TURN/TURNS URLs for NAT traversal.
- `WEBRTC_TURN_SECRET`: Shared coturn/TURN REST secret (backend generates short-lived HMAC-SHA1 credentials; never exposed to React).

## 4. Running Locally

```powershell
# 1. Start Redis
docker run --name healthcare-redis -p 6379:6379 -d redis:7-alpine

# 2. Start Daphne ASGI server
cd backend
.\.venv\Scripts\daphne.exe -b 127.0.0.1 -p 8000 config.asgi:application

# 3. Start React frontend
cd frontend
npm run dev
```

## 5. Production Requirements

- **HTTPS Required:** Browsers block `navigator.mediaDevices.getUserMedia()` on non-localhost HTTP origins. HTTPS + `WSS` is mandatory in production.
- **TURN Service Required:** STUN alone fails behind symmetric NATs and strict corporate/mobile firewalls; a production TURN server (e.g. `coturn` or managed TURN) is required for reliable connectivity.
- **Browser Compatibility:** Tested against standard WebRTC APIs (`RTCPeerConnection`, `getUserMedia`) supported in modern Chrome, Edge, Firefox, and Safari.
