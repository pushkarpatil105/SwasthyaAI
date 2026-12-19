import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import apiClient from "../api/client";
import { useAuth } from "./AuthContext";
import NotificationToast from "../components/NotificationToast";

const NotificationContext = createContext(null);

function buildWebSocketUrl(ticket) {
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";
  const url = new URL(apiBase);
  const wsProtocol = url.protocol === "https:" ? "wss:" : "ws:";
  return `${wsProtocol}//${url.host}/ws/notifications/?ticket=${encodeURIComponent(ticket)}`;
}

function devLog(...args) {
  if (import.meta.env.DEV) {
    console.debug("[NotificationsWS]", ...args);
  }
}

export function NotificationProvider({ children }) {
  const { user, loading: authLoading } = useAuth();
  const userId = user?.id ?? null;

  const [notifications, setNotifications] = useState([]);
  const [popups, setPopups] = useState([]);
  const dismissPopup = useCallback((id) => {
    setPopups(queue => queue.filter(item => item.id !== id));
  }, []);
  const [unreadCount, setUnreadCount] = useState(0);
  const [consultationRefreshTick, setConsultationRefreshTick] = useState(0);
  const [incomingCall, setIncomingCall] = useState(null);
  const [declinedCall, setDeclinedCall] = useState(null);
  const [rejectingId, setRejectingId] = useState(null);
  const [rejectError, setRejectError] = useState(null);

  const clearIncomingCall = useCallback((sessionId) => {
    setIncomingCall(current => current?.session_id === sessionId ? null : current);
  }, []);

  useEffect(() => {
    if (!incomingCall) return;
    const timer = setTimeout(
      () => clearIncomingCall(incomingCall.session_id),
      (incomingCall.ring_timeout_seconds ?? 60) * 1000
    );
    return () => clearTimeout(timer);
  }, [incomingCall, clearIncomingCall]);

  const declineCall = useCallback(async (consultationId, sessionId) => {
    setRejectingId(sessionId);
    setRejectError(null);
    try {
      await apiClient.post(`/consultations/${consultationId}/call/${sessionId}/transition/`, {
        action: "reject",
      }, { timeout: 10000 });
      clearIncomingCall(sessionId);
      return true;
    } catch (err) {
      setRejectError({
        sessionId,
        message: err.response?.data?.detail || "Unable to decline the call. Please try again.",
        stale: [400, 403, 404].includes(err.response?.status),
      });
      return false;
    } finally {
      setRejectingId(current => current === sessionId ? null : current);
    }
  }, [clearIncomingCall]);

  useEffect(() => {
    if (!declinedCall) return;
    const timer = setTimeout(() => setDeclinedCall(null), 12000);
    return () => clearTimeout(timer);
  }, [declinedCall]);

  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const heartbeatTimerRef = useRef(null);
  const attemptRef = useRef(0);
  const isConnectingRef = useRef(false);

  const refreshFromRest = useCallback(async () => {
    if (!userId) return;
    try {
      const [listRes, countRes] = await Promise.all([
        apiClient.get("/notifications/"),
        apiClient.get("/notifications/unread-count/"),
      ]);
      setNotifications(listRes.data || []);
      setUnreadCount(countRes.data?.unread_count ?? 0);
    } catch {
      // Keep existing state if transient error occurs
    }
  }, [userId]);

  useEffect(() => {
    setPopups([]);
    if (authLoading || !userId) {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (heartbeatTimerRef.current) {
        clearInterval(heartbeatTimerRef.current);
        heartbeatTimerRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close(1000, "logout");
        wsRef.current = null;
      }
      isConnectingRef.current = false;
      setNotifications([]);
      setUnreadCount(0);
      setIncomingCall(null);
      setDeclinedCall(null);
      setRejectError(null);
      return;
    }

    let cancelled = false;
    const delivered = new Set();
    attemptRef.current = 0;

    function clearHeartbeat() {
      if (heartbeatTimerRef.current) {
        clearInterval(heartbeatTimerRef.current);
        heartbeatTimerRef.current = null;
      }
    }

    async function connectSocket() {
      if (cancelled || isConnectingRef.current) return;
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return;

      isConnectingRef.current = true;
      await refreshFromRest();
      if (cancelled) {
        isConnectingRef.current = false;
        return;
      }

      try {
        // Always fetch a fresh single-use ticket for each connection attempt
        const ticketRes = await apiClient.post("/notifications/ws-ticket/");
        if (cancelled) {
          isConnectingRef.current = false;
          return;
        }
        const ws = new WebSocket(buildWebSocketUrl(ticketRes.data.ticket));
        wsRef.current = ws;

        ws.onopen = () => {
          isConnectingRef.current = false;
          attemptRef.current = 0;
          devLog("open");
          clearHeartbeat();
          heartbeatTimerRef.current = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: "ping" }));
            }
          }, 25000);
        };

        ws.onmessage = (event) => {
          if (cancelled) return;
          try {
            const payload = JSON.parse(event.data);
            if (payload?.type === "pong") return;
            if (payload?.event === "notification") {
              if (!payload.id || delivered.has(payload.id)) return;
              delivered.add(payload.id);
              setPopups(queue => [...queue, { ...payload, userId }]);
              setNotifications((prev) => {
                if (prev.some((n) => n.id === payload.id)) return prev;
                return [payload, ...prev];
              });
              setUnreadCount((c) => c + 1);
              setConsultationRefreshTick((t) => t + 1);
            } else if (payload?.event === "incoming_call") {
              setIncomingCall(payload);
              setDeclinedCall(null);
              setConsultationRefreshTick(t => t + 1);
            } else if (payload?.event === "call_ended") {
              clearIncomingCall(payload.session_id);
              setConsultationRefreshTick(t => t + 1);
            } else if (payload?.event === "call_declined") {
              setDeclinedCall(payload);
            }
          } catch {
            // Ignore non-JSON frames
          }
        };

        ws.onerror = () => {
          devLog("error");
        };

        ws.onclose = (event) => {
          isConnectingRef.current = false;
          clearHeartbeat();
          if (wsRef.current === ws) {
            wsRef.current = null;
          }
          devLog("close", { code: event.code, reason: event.reason });
          if (cancelled) return;
          // Do not spin-reconnect on explicit auth/permission rejection (4001/4003)
          if (event.code === 4001 || event.code === 4003) return;
          const delayMs = Math.min(30000, 1000 * 2 ** attemptRef.current);
          attemptRef.current += 1;
          reconnectTimerRef.current = setTimeout(connectSocket, delayMs);
        };
      } catch {
        isConnectingRef.current = false;
        if (!cancelled) {
          const delayMs = Math.min(30000, 1000 * 2 ** attemptRef.current);
          attemptRef.current += 1;
          reconnectTimerRef.current = setTimeout(connectSocket, delayMs);
        }
      }
    }

    connectSocket();

    return () => {
      cancelled = true;
      isConnectingRef.current = false;
      clearHeartbeat();
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close(1000, "unmount");
        wsRef.current = null;
      }
    };
  }, [authLoading, userId, refreshFromRest]);

  const markRead = useCallback(async (notificationId) => {
    try {
      await apiClient.post(`/notifications/${notificationId}/read/`);
      setNotifications((prev) =>
        prev.map((n) => (n.id === notificationId ? { ...n, is_read: true } : n))
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // Ignore transient error
    }
  }, []);

  const markAllRead = useCallback(async () => {
    try {
      await apiClient.post("/notifications/read-all/");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore transient error
    }
  }, []);

  return (
    <NotificationContext.Provider
      value={{
        notifications,
        unreadCount,
        consultationRefreshTick,
        incomingCall,
        clearIncomingCall,
        declineCall,
        rejectingId,
        rejectError,
        declinedCall,
        clearDeclinedCall: () => setDeclinedCall(null),
        refreshFromRest,
        markRead,
        markAllRead,
      }}
    >
      {children}
      {userId && popups[0]?.userId === userId && !incomingCall && (
        <NotificationToast key={popups[0].id} item={popups[0]} onDismiss={dismissPopup} />
      )}
    </NotificationContext.Provider>
  );
}

export function useNotifications() {
  const ctx = useContext(NotificationContext);
  if (!ctx) {
    throw new Error("useNotifications must be used inside NotificationProvider");
  }
  return ctx;
}
