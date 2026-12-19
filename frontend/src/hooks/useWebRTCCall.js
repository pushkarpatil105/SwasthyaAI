import { useCallback, useEffect, useRef, useState } from "react";
import apiClient, { getAccessToken } from "../api/client";
import { useNotifications } from "../context/NotificationContext";

function buildCallWsUrl(consultationId, ticket) {
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";
  const url = new URL(apiBase);
  const wsProtocol = url.protocol === "https:" ? "wss:" : "ws:";
  return `${wsProtocol}//${url.host}/ws/consultations/${consultationId}/call/?ticket=${encodeURIComponent(ticket)}`;
}

function devLog(...args) {
  if (import.meta.env.DEV) {
    console.debug("[WebRTCCall]", ...args);
  }
}

function formatMediaError(err) {
  if (!err) return "Could not access camera or microphone.";
  if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
    return "Camera or microphone permission was denied. Please allow access in your browser settings.";
  }
  if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
    return "No camera or microphone device was found.";
  }
  return err.message || "Unable to access media devices.";
}

export function useWebRTCCall(consultationId, currentUserId) {
  const { incomingCall, clearIncomingCall, declinedCall, declineCall, rejectingId, rejectError } = useNotifications();

  const [config, setConfig] = useState(null);
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [callState, setCallState] = useState("idle");
  const [activeSession, setActiveSession] = useState(null);
  const [error, setError] = useState("");
  const [audioOnly, setAudioOnly] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isCameraOff, setIsCameraOff] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [iceConnectionState, setIceConnectionState] = useState("new");

  const localStreamRef = useRef(null);
  const remoteStreamRef = useRef(null);
  const pcRef = useRef(null);
  const wsRef = useRef(null);
  const sessionRef = useRef(null);
  const offerRef = useRef(null);
  const pendingIceRef = useRef([]);
  const callStateRef = useRef("idle");
  const manualCloseRef = useRef(false);
  const wsHeartbeatRef = useRef(null);
  const wsReconnectTimerRef = useRef(null);
  const wsReconnectAttemptsRef = useRef(0);

  const [localStream, setLocalStream] = useState(null);
  const [remoteStream, setRemoteStream] = useState(null);

  const updateCallState = useCallback((nextState) => {
    callStateRef.current = nextState;
    setCallState(nextState);
  }, []);

  const generation = useRef(0);
  const endSession = useCallback((sid) => apiClient.post(
    `/consultations/${consultationId}/call/${sid}/transition/`,
    { action: "end" }, { timeout: 10000 }
  ), [consultationId]);

  const showExisting = useCallback(session => {
    sessionRef.current = session;
    setActiveSession(session);
    updateCallState(session.status === "RINGING" && session.initiated_by_id !== currentUserId
      ? "ringing_incoming" : "existing");
  }, [currentUserId, updateCallState]);

  const clearWsTimers = useCallback(() => {
    if (wsHeartbeatRef.current) {
      clearInterval(wsHeartbeatRef.current);
      wsHeartbeatRef.current = null;
    }
    if (wsReconnectTimerRef.current) {
      clearTimeout(wsReconnectTimerRef.current);
      wsReconnectTimerRef.current = null;
    }
  }, []);

  const closeSignalingSocketOnly = useCallback(() => {
    offerRef.current = null;
    clearWsTimers();
    if (wsRef.current) {
      wsRef.current.onclose = null;
      wsRef.current.onerror = null;
      wsRef.current.onmessage = null;
      wsRef.current.close(1000, "cleanup");
      wsRef.current = null;
    }
  }, [clearWsTimers]);

  const cleanupMediaAndPeer = useCallback(() => {
    generation.current++;
    manualCloseRef.current = true;
    wsReconnectAttemptsRef.current = 0;
    closeSignalingSocketOnly();

    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((track) => track.stop());
      localStreamRef.current = null;
    }
    setLocalStream(null);

    if (remoteStreamRef.current) {
      remoteStreamRef.current.getTracks().forEach((track) => track.stop());
      remoteStreamRef.current = null;
    }
    setRemoteStream(null);

    if (pcRef.current) {
      pcRef.current.onicecandidate = null;
      pcRef.current.ontrack = null;
      pcRef.current.onconnectionstatechange = null;
      pcRef.current.oniceconnectionstatechange = null;
      pcRef.current.onicegatheringstatechange = null;
      pcRef.current.onsignalingstatechange = null;
      pcRef.current.close();
      pcRef.current = null;
    }

    pendingIceRef.current = [];
    setIceConnectionState("new");
  }, [closeSignalingSocketOnly]);

  const finishDeclined = useCallback((sessionId) => {
    if (sessionRef.current?.id !== sessionId || callStateRef.current !== "ringing_outgoing") return;
    cleanupMediaAndPeer();
    sessionRef.current = null;
    setActiveSession(null);
    setError("");
    updateCallState("declined");
  }, [cleanupMediaAndPeer, updateCallState]);

  // Either socket can deliver a decline first, including before /start/ returns.
  useEffect(() => {
    if (declinedCall?.consultation_id === consultationId && declinedCall.session_id === activeSession?.id) {
      finishDeclined(declinedCall.session_id);
    }
  }, [declinedCall, consultationId, activeSession, finishDeclined]);

  // Recover a missed signal during a disconnect. Stop checking as soon as ringing ends.
  useEffect(() => {
    const sid = activeSession?.id;
    if (!sid || !["ringing_outgoing", "ringing_incoming", "existing", "connecting"].includes(callState)) return;
    const controller = new AbortController();
    let timer;
    async function checkSession() {
      try {
        const { data } = await apiClient.get(`/consultations/${consultationId}/call/sessions/`, {
          params: { session_id: sid }, signal: controller.signal, timeout: 8000,
        });
        if (controller.signal.aborted || sessionRef.current?.id !== sid || callStateRef.current !== callState) return;
        const session = data.find(item => item.id === sid);
        // A fast answer may arrive before the caller joins the signaling room.
        if (callState === "ringing_outgoing" && session?.status === "CONNECTED" && offerRef.current) {
          await offerRef.current();
          return;
        }
        if (callState === "ringing_outgoing" && session?.status === "ENDED" && session.end_reason === "rejected") {
          finishDeclined(sid);
          return;
        }
        if (["MISSED", "FAILED", "ENDED"].includes(session?.status)) {
          cleanupMediaAndPeer();
          sessionRef.current = null;
          setActiveSession(null);
          updateCallState("ended");
          return;
        }
      } catch {
        // A transient network error is not a decline.
      }
      if (!controller.signal.aborted) timer = setTimeout(checkSession, 5000);
    }
    timer = setTimeout(checkSession, 5000);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [activeSession, callState, consultationId, finishDeclined, cleanupMediaAndPeer, updateCallState]);

  // Load consultation call config & ICE servers
  useEffect(() => {
    let active = true;
    setLoadingConfig(true);
    setError("");
    (async () => {
      try {
        const res = await apiClient.get(`/consultations/${consultationId}/call/config/`);
        if (!active) return;
        setConfig(res.data);
        if (res.data.active_session) showExisting(res.data.active_session);
      } catch (err) {
        if (active) {
          setError(err.response?.data?.detail || "You cannot access this consultation call.");
        }
      } finally {
        if (active) setLoadingConfig(false);
      }
    })();

    function leavePage() {
      const sid = sessionRef.current?.id;
      if (!sid || !pcRef.current) return;
      // The browser may tear down the socket before Django receives a final frame.
      fetch(`${apiClient.defaults.baseURL}/consultations/${consultationId}/call/${sid}/transition/`, {
        method: "POST", keepalive: true, credentials: "include",
        headers: { Authorization: `Bearer ${getAccessToken()}`, "Content-Type": "application/json" },
        body: JSON.stringify({ action: "end" }),
      }).catch(() => {});
      cleanupMediaAndPeer();
      showExisting(sessionRef.current);
    }
    window.addEventListener("pagehide", leavePage);
    return () => {
      active = false;
      window.removeEventListener("pagehide", leavePage);
      if (pcRef.current && sessionRef.current) endSession(sessionRef.current.id).catch(() => {});
      sessionRef.current = null;
      setActiveSession(null);
      updateCallState("idle");
      cleanupMediaAndPeer();
    };
  }, [consultationId, cleanupMediaAndPeer, updateCallState, showExisting, endSession]);

  // Sync real-time incoming call notification if callee is already on the call page
  useEffect(() => {
    if (!incomingCall || incomingCall.consultation_id !== consultationId) return;
    if (["idle", "ended", "failed", "declined"].includes(callStateRef.current)) {
      const nextSession = {
        id: incomingCall.session_id,
        consultation_id: consultationId,
        status: "RINGING",
      };
      setActiveSession(nextSession);
      sessionRef.current = nextSession;
      setError("");
      updateCallState("ringing_incoming");
    }
    clearIncomingCall(incomingCall.session_id);
  }, [incomingCall, consultationId, clearIncomingCall, updateCallState]);

  // Call duration timer while connected
  useEffect(() => {
    if (callState !== "connected" && callState !== "reconnecting") {
      setElapsedSeconds(0);
      return;
    }
    if (callState !== "connected") return;
    const timer = setInterval(() => {
      setElapsedSeconds((s) => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [callState]);

  const acquireLocalMedia = useCallback(async (onlyAudio) => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const msg = "Media devices API is unavailable in this browser context.";
      devLog("media error", msg);
      throw new Error(msg);
    }
    const version = generation.current;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: !onlyAudio,
      });
      if (version !== generation.current) {
        stream.getTracks().forEach(track => track.stop());
        throw new Error("Call closed");
      }
      localStreamRef.current = stream;
      setLocalStream(stream);
      setIsMuted(false);
      setIsCameraOff(onlyAudio);
      return stream;
    } catch (err) {
      const msg = formatMediaError(err);
      devLog("media permission/device error", err?.name, msg);
      throw new Error(msg);
    }
  }, []);

  const createPeerConnection = useCallback(
    (iceServers, stream, sendSignal, sessionId) => {
      if (pcRef.current) {
        pcRef.current.close();
      }
      const pc = new RTCPeerConnection({ iceServers, iceCandidatePoolSize: 1 });
      pcRef.current = pc;

      stream.getTracks().forEach((track) => pc.addTrack(track, stream));

      const remote = new MediaStream();
      remoteStreamRef.current = remote;
      setRemoteStream(remote);

      pc.ontrack = (event) => {
        const incomingTracks =
          event.streams && event.streams[0] ? event.streams[0].getTracks() : [event.track];
        incomingTracks.forEach((track) => {
          if (track && !remote.getTracks().some((t) => t.id === track.id)) {
            remote.addTrack(track);
          }
        });
        setRemoteStream(new MediaStream(remote.getTracks()));
      };

      pc.onicecandidate = (event) => {
        if (event.candidate) {
          sendSignal({
            type: "ICE_CANDIDATE",
            session_id: sessionId,
            candidate: event.candidate.toJSON(),
          });
        }
      };

      pc.onicegatheringstatechange = () => {
        devLog("iceGatheringState", pc.iceGatheringState);
      };

      pc.onsignalingstatechange = () => {
        devLog("signalingState", pc.signalingState);
      };

      pc.oniceconnectionstatechange = () => {
        devLog("iceConnectionState", pc.iceConnectionState);
        setIceConnectionState(pc.iceConnectionState);
        if (pc.iceConnectionState === "connected" || pc.iceConnectionState === "completed") {
          setError("");
          updateCallState("connected");
        } else if (pc.iceConnectionState === "disconnected") {
          if (callStateRef.current === "connected") {
            updateCallState("reconnecting");
          }
        } else if (pc.iceConnectionState === "failed") {
          setError("WebRTC ICE connection failed. A TURN server may be required on this network.");
          updateCallState("failed");
          cleanupMediaAndPeer();
        }
      };

      pc.onconnectionstatechange = () => {
        devLog("connectionState", pc.connectionState);
        if (pc.connectionState === "connected") {
          setError("");
          updateCallState("connected");
        } else if (pc.connectionState === "disconnected") {
          if (callStateRef.current === "connected") {
            updateCallState("reconnecting");
          }
        } else if (pc.connectionState === "failed") {
          setError("WebRTC peer connection failed. A TURN server may be required on this network.");
          updateCallState("failed");
          cleanupMediaAndPeer();
        }
      };

      return pc;
    },
    [cleanupMediaAndPeer, updateCallState]
  );

  const attachSignalingSocket = useCallback(
    async (sessionId, isInitiator, pc, isReconnect = false, ticket = null) => {
      closeSignalingSocketOnly();
      manualCloseRef.current = false;

      const ticketRes = ticket || await apiClient.post("/notifications/ws-ticket/");
      if (pcRef.current !== pc || manualCloseRef.current) return;
      const ws = new WebSocket(buildCallWsUrl(consultationId, ticketRes.data.ticket));
      wsRef.current = ws;

      const sendSignal = (payload) => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify(payload));
        }
      };

      // Update onicecandidate so reconnected WS can relay any new candidates
      pc.onicecandidate = (event) => {
        if (event.candidate) {
          sendSignal({
            type: "ICE_CANDIDATE",
            session_id: sessionId,
            candidate: event.candidate.toJSON(),
          });
        }
      };

      ws.onopen = () => {
        if (wsRef.current !== ws) return;
        if (isInitiator) {
          offerRef.current = async () => {
            if (callStateRef.current !== "ringing_outgoing" || pcRef.current !== pc) return;
            updateCallState("connecting");
            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);
            sendSignal({
              type: "OFFER",
              session_id: sessionId,
              sdp: { type: offer.type, sdp: offer.sdp },
            });
          };
        }
        wsReconnectAttemptsRef.current = 0;
        devLog("ws open", { isReconnect });
        wsHeartbeatRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "PING" }));
          }
        }, 25000);

        if (!isReconnect) {
          if (isInitiator) {
            sendSignal({ type: "CALL_INVITE", session_id: sessionId });
          } else {
            sendSignal({ type: "CALL_ACCEPT", session_id: sessionId });
          }
        }
      };

      ws.onmessage = async (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "PONG") return;
          if (msg.session_id && msg.session_id !== sessionId) return;
          devLog("ws message", msg.type || "error");
          if (msg.error) {
            setError(msg.error);
            return;
          }

          if (msg.type === "CALL_INVITE" && !isInitiator) {
            if (callStateRef.current === "idle") {
              updateCallState("ringing_incoming");
            }
          } else if (msg.type === "CALL_ACCEPT" && isInitiator) {
            await offerRef.current?.();
          } else if (msg.type === "OFFER") {
            updateCallState("connecting");
            await pc.setRemoteDescription(new RTCSessionDescription(msg.sdp));
            for (const cand of pendingIceRef.current) {
              await pc.addIceCandidate(new RTCIceCandidate(cand));
            }
            pendingIceRef.current = [];
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);
            sendSignal({
              type: "ANSWER",
              session_id: sessionId,
              sdp: { type: answer.type, sdp: answer.sdp },
            });
          } else if (msg.type === "ANSWER") {
            await pc.setRemoteDescription(new RTCSessionDescription(msg.sdp));
            for (const cand of pendingIceRef.current) {
              await pc.addIceCandidate(new RTCIceCandidate(cand));
            }
            pendingIceRef.current = [];
          } else if (msg.type === "ICE_CANDIDATE") {
            if (pc.remoteDescription) {
              await pc.addIceCandidate(new RTCIceCandidate(msg.candidate));
            } else {
              pendingIceRef.current.push(msg.candidate);
            }
          } else if (msg.type === "CALL_REJECT") {
            finishDeclined(sessionId);
          } else if (msg.type === "CALL_END") {
            sessionRef.current = null;
            setActiveSession(null);
            updateCallState("ended");
            cleanupMediaAndPeer();
          }
        } catch (err) {
          devLog("signaling handler error", err?.message);
          setError(err?.message || "WebRTC signaling error occurred.");
        }
      };

      ws.onerror = () => {
        devLog("ws error");
      };

      ws.onclose = (event) => {
        clearWsTimers();
        if (wsRef.current === ws) {
          wsRef.current = null;
          offerRef.current = null;
        }
        devLog("ws close", { code: event.code, reason: event.reason });
        if (manualCloseRef.current) return;

        // Authorization rejected: stop call cleanly
        if (event.code === 4001 || event.code === 4003) {
          setError("Call authorization expired or was rejected.");
          updateCallState("failed");
          cleanupMediaAndPeer();
          return;
        }

        // Keep active RTCPeerConnection alive; reconnect signaling only if session is still valid
        const activeStates = ["ringing_outgoing", "connecting", "connected", "reconnecting"];
        if (activeStates.includes(callStateRef.current) && wsReconnectAttemptsRef.current < 5) {
          const delayMs = Math.min(15000, 1000 * 2 ** wsReconnectAttemptsRef.current);
          wsReconnectAttemptsRef.current += 1;
          wsReconnectTimerRef.current = setTimeout(async () => {
            if (manualCloseRef.current) return;
            try {
              const cfgRes = await apiClient.get(`/consultations/${consultationId}/call/config/`);
              if (manualCloseRef.current || pcRef.current !== pc) return;
              if (cfgRes.data?.active_session?.id === sessionId) {
                await attachSignalingSocket(sessionId, isInitiator, pc, true);
              } else if (callStateRef.current !== "ringing_outgoing") {
                updateCallState("ended");
                cleanupMediaAndPeer();
              }
            } catch {
              // If config fails permanently, leave peer connection intact until ICE fails or user ends
            }
          }, delayMs);
        }
      };
    },
    [consultationId, closeSignalingSocketOnly, clearWsTimers, cleanupMediaAndPeer, updateCallState, finishDeclined]
  );

  const openSignalingSocket = useCallback(
    async (sessionId, isInitiator, iceServers, stream, ticket) => {
      const noopSend = () => {};
      const pc = createPeerConnection(iceServers, stream, noopSend, sessionId);
      await attachSignalingSocket(sessionId, isInitiator, pc, false, ticket);
    },
    [createPeerConnection, attachSignalingSocket]
  );

  const startCall = useCallback(async () => {
    if (!config || !["idle", "ended", "failed", "declined"].includes(callStateRef.current)) return;
    const version = generation.current;
    updateCallState("starting");
    setError("");
    try {
      const stream = await acquireLocalMedia(audioOnly);
      if (version !== generation.current) return;
      // Fetch the single-use ticket while the server creates the session.
      const ticket = apiClient.post("/notifications/ws-ticket/").catch(() => null);
      const { data: session } = await apiClient.post(`/consultations/${consultationId}/call/start/`);
      if (version !== generation.current) {
        await endSession(session.id);
        return;
      }
      setActiveSession(session);
      sessionRef.current = session;
      updateCallState("ringing_outgoing");
      const ready = await ticket;
      if (version === generation.current) await openSignalingSocket(session.id, true, config.ice_servers, stream, ready);
    } catch (err) {
      if (version !== generation.current) return;
      cleanupMediaAndPeer();
      const existing = err.response?.data?.active_session || sessionRef.current;
      if (existing) return showExisting(existing);
      setError(err.response?.data?.detail || err.message || "Could not start call.");
      updateCallState("idle");
    }
  }, [config, audioOnly, consultationId, acquireLocalMedia, openSignalingSocket, cleanupMediaAndPeer, updateCallState, showExisting, endSession]);

  const acceptCall = useCallback(async () => {
    if (!config || !sessionRef.current || callStateRef.current !== "ringing_incoming") return;
    const version = generation.current;
    setError("");
    const sid = sessionRef.current.id;
    updateCallState("connecting");
    try {
      const stream = await acquireLocalMedia(audioOnly);
      if (version === generation.current) await openSignalingSocket(sid, false, config.ice_servers, stream);
    } catch (err) {
      if (version !== generation.current) return;
      cleanupMediaAndPeer();
      setError(err.response?.data?.detail || err.message || "Could not join call.");
      updateCallState("ringing_incoming");
    }
  }, [config, audioOnly, acquireLocalMedia, openSignalingSocket, cleanupMediaAndPeer, updateCallState]);

  const rejectCall = useCallback(async () => {
    const sid = sessionRef.current?.id;
    if (!sid || callStateRef.current !== "ringing_incoming") return;
    if (await declineCall(consultationId, sid) && sessionRef.current?.id === sid) {
      cleanupMediaAndPeer();
      sessionRef.current = null;
      setActiveSession(null);
      setError("");
      updateCallState("ended");
    }
  }, [consultationId, declineCall, cleanupMediaAndPeer, updateCallState]);

  const endCall = useCallback(async () => {
    const sid = sessionRef.current?.id;
    if (!sid || callStateRef.current === "ending") return;
    cleanupMediaAndPeer();
    updateCallState("ending");
    setError("");
    try {
      await endSession(sid);
      if (sessionRef.current?.id !== sid) return;
      sessionRef.current = null;
      setActiveSession(null);
      updateCallState("ended");
    } catch (err) {
      if (sessionRef.current?.id !== sid) return;
      setError(err.response?.data?.detail || "Could not close the call. Please retry.");
      updateCallState("existing");
    }
  }, [endSession, cleanupMediaAndPeer, updateCallState]);

  useEffect(() => {
    if (!["connecting", "reconnecting", "failed"].includes(callState) || !activeSession) return;
    const timer = setTimeout(endCall, callState === "failed" ? 0 : 30000);
    return () => clearTimeout(timer);
  }, [callState, activeSession, endCall]);

  const toggleMute = useCallback(() => {
    if (!localStreamRef.current) return;
    localStreamRef.current.getAudioTracks().forEach((t) => {
      t.enabled = !t.enabled;
      setIsMuted(!t.enabled);
    });
  }, []);

  const toggleCamera = useCallback(() => {
    if (!localStreamRef.current) return;
    localStreamRef.current.getVideoTracks().forEach((t) => {
      t.enabled = !t.enabled;
      setIsCameraOff(!t.enabled);
    });
  }, []);

  return {
    config,
    loadingConfig,
    callState,
    iceConnectionState,
    activeSession,
    error: rejectError && rejectError.sessionId === activeSession?.id ? rejectError.message : error,
    rejecting: rejectingId === activeSession?.id,
    audioOnly,
    setAudioOnly,
    isMuted,
    isCameraOff,
    elapsedSeconds,
    localStream,
    remoteStream,
    startCall,
    acceptCall,
    rejectCall,
    endCall,
    toggleMute,
    toggleCamera,
  };
}
