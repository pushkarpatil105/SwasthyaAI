import { useEffect, useRef } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  Loader2,
  Mic,
  MicOff,
  Phone,
  PhoneOff,
  Video,
  VideoOff,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useWebRTCCall } from "../hooks/useWebRTCCall";

function formatDuration(totalSeconds) {
  const mins = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const secs = String(totalSeconds % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

const CALL_STATE_META = {
  starting: {
    label: "Starting call…",
    badge: "border-blue-200 bg-blue-50 text-blue-800",
    remotePlaceholder: "Preparing camera and microphone…",
  },
  ending: {
    label: "Ending call…",
    badge: "border-slate-200 bg-slate-50 text-slate-800",
    remotePlaceholder: "Closing the call…",
  },
  existing: {
    label: "Active call",
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    remotePlaceholder: "An earlier call is still open.",
  },
  idle: {
    label: "Ready to Call",
    badge: "border-slate-200 bg-slate-100 text-slate-700",
    remotePlaceholder: "Start the call or wait for the other participant to call you.",
  },
  ringing_outgoing: {
    label: "Ringing...",
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    remotePlaceholder: "Calling participant... waiting for them to answer.",
  },
  ringing_incoming: {
    label: "Incoming Call",
    badge: "border-teal-200 bg-teal-50 text-teal-800",
    remotePlaceholder: "Incoming call — click Accept to connect.",
  },
  connecting: {
    label: "Connecting...",
    badge: "border-blue-200 bg-blue-50 text-blue-800",
    remotePlaceholder: "Establishing encrypted peer-to-peer connection...",
  },
  connected: {
    label: "Connected",
    badge: "border-teal-200 bg-teal-50 text-teal-800",
    remotePlaceholder: "Connected (audio-only or remote camera is off).",
  },
  reconnecting: {
    label: "Reconnecting...",
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    remotePlaceholder: "Connection interrupted — attempting to reconnect...",
  },
  failed: {
    label: "Connection Failed",
    badge: "border-red-200 bg-red-50 text-red-800",
    remotePlaceholder: "Call disconnected or failed to connect.",
  },
  declined: {
    label: "Call declined",
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    remotePlaceholder: "The other participant declined your call.",
  },
  ended: {
    label: "Call Ended",
    badge: "border-slate-200 bg-slate-100 text-slate-700",
    remotePlaceholder: "Call ended. You can start a new call if needed.",
  },
};

export default function ConsultationCallPage() {
  const { consultationId } = useParams();
  const { user } = useAuth();
  const localVideoRef = useRef(null);
  const remoteVideoRef = useRef(null);

  const {
    config,
    loadingConfig,
    callState,
    iceConnectionState,
    error,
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
    rejecting,
    endCall,
    toggleMute,
    toggleCamera,
  } = useWebRTCCall(consultationId, user?.id);

  useEffect(() => {
    if (localVideoRef.current) {
      localVideoRef.current.srcObject = localStream || null;
    }
  }, [localStream]);

  useEffect(() => {
    if (remoteVideoRef.current) {
      remoteVideoRef.current.srcObject = remoteStream || null;
    }
  }, [remoteStream]);

  const backUrl = user?.role === "DOCTOR" ? "/doctor/consultations" : "/patient/consultations";

  if (loadingConfig) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-12 text-sm text-slate-600">
        Checking consultation call authorization...
      </main>
    );
  }

  if (!config) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-12">
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-900">
          <p className="font-semibold">Call Unavailable</p>
          <p className="mt-1">{error}</p>
          <Link to={backUrl} className="mt-4 inline-block font-semibold underline">
            Back to Consultations
          </Link>
        </div>
      </main>
    );
  }

  const consultation = config.consultation;
  const stateMeta = CALL_STATE_META[callState] || CALL_STATE_META.idle;
  const hasRemoteVideo = Boolean(remoteStream && remoteStream.getVideoTracks().length > 0);
  const canStartCall = ["idle", "ended", "failed", "declined"].includes(callState);
  const peerName = user?.role === "DOCTOR" ? consultation.patient_name : consultation.doctor_name;

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Video Consultation</h1>
          <p className="mt-1 text-sm text-slate-600">
            {consultation.doctor_name} &amp; {consultation.patient_name} ·{" "}
            {new Date(consultation.slot_start_time).toLocaleString()}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${stateMeta.badge}`}>
            {callState === "connected"
              ? `${stateMeta.label} · ${formatDuration(elapsedSeconds)}`
              : stateMeta.label}
          </span>
          <Link
            to={backUrl}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Back
          </Link>
        </div>
      </div>

      {callState === "existing" && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          <p>A call is already open. Ending it disconnects both sides and lets you call again. Your booking stays accepted.</p>
          <button type="button" onClick={endCall} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white">
            End active call
          </button>
        </div>
      )}
      {callState === "declined" && (
        <div role="status" className="mb-5 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-950">
          <PhoneOff size={20} />
          <p><strong>{peerName} declined your call.</strong> You can try again later.</p>
        </div>
      )}
      {error && (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {callState === "ringing_incoming" && (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-teal-700 bg-teal-50 p-5">
          <div>
            <p className="font-semibold text-teal-900">Incoming Consultation Call</p>
            <p className="text-xs text-teal-800">
              Grant camera/microphone access to join the call.
            </p>
          </div>
          <div className="flex gap-2.5">
            <button
              type="button"
              onClick={acceptCall}
              disabled={rejecting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
            >
              <Phone className="h-4 w-4" />
              Accept
            </button>
            <button
              type="button"
              onClick={rejectCall}
              disabled={rejecting}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-4 py-2 text-xs font-semibold text-red-700 hover:bg-red-50"
            >
              <PhoneOff className="h-4 w-4" />
              {rejecting ? "Declining…" : "Decline"}
            </button>
          </div>
        </div>
      )}

      <div className="grid gap-5 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="mb-2 text-xs font-semibold text-slate-600">Remote Participant</p>
          <div className="relative aspect-video w-full overflow-hidden rounded-lg bg-slate-900">
            <video
              ref={remoteVideoRef}
              autoPlay
              playsInline
              className="h-full w-full object-cover"
            />
            {(!hasRemoteVideo || callState !== "connected") && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-900/90 px-4 text-center text-xs text-slate-200">
                {(callState === "connecting" ||
                  callState === "ringing_outgoing" ||
                  callState === "reconnecting") && (
                  <Loader2 className="mb-2 h-6 w-6 animate-spin text-teal-400" />
                )}
                <p className="font-medium">{stateMeta.remotePlaceholder}</p>
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="mb-2 text-xs font-semibold text-slate-600">Your Preview</p>
          <div className="relative aspect-video w-full overflow-hidden rounded-lg bg-slate-900">
            <video
              ref={localVideoRef}
              autoPlay
              playsInline
              muted
              className="h-full w-full object-cover"
            />
            {(!localStream || audioOnly || isCameraOff) && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-900/90 px-4 text-center text-xs text-slate-200">
                <VideoOff className="mb-2 h-6 w-6 text-slate-400" />
                <p>
                  {!localStream
                    ? "Your camera preview will appear when you join."
                    : audioOnly
                    ? "Audio-only mode enabled."
                    : "Camera is turned off."}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      <section className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={audioOnly}
              disabled={!canStartCall}
              onChange={(e) => setAudioOnly(e.target.checked)}
              className="rounded border-slate-300"
            />
            Audio-only mode
          </label>
          <span className="text-xs text-slate-500">
            Status: {stateMeta.label} · ICE: {iceConnectionState}
          </span>
        </div>

        <div className="flex flex-wrap gap-2.5">
          {canStartCall && (
            <button
              type="button"
              onClick={startCall}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
            >
              <Phone className="h-4 w-4" />
              {callState === "declined" ? "Call again" : callState === "failed" ? "Retry Call" : "Start Call"}
            </button>
          )}

          {localStream && (
            <>
              <button
                type="button"
                onClick={toggleMute}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                {isMuted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                {isMuted ? "Unmute" : "Mute"}
              </button>

              {!audioOnly && (
                <button
                  type="button"
                  onClick={toggleCamera}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {isCameraOff ? (
                    <VideoOff className="h-4 w-4" />
                  ) : (
                    <Video className="h-4 w-4" />
                  )}
                  {isCameraOff ? "Camera On" : "Camera Off"}
                </button>
              )}

              {callState !== "starting" && <button
                type="button"
                onClick={endCall}
                className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700"
              >
                <PhoneOff className="h-4 w-4" />
                End Call
              </button>}
            </>
          )}
        </div>
      </section>
    </main>
  );
}
