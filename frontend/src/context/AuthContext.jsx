import { createContext, useContext, useEffect, useState } from "react";
import apiClient, { refreshAccessToken, setAccessToken } from "../api/client";

const AuthContext = createContext(null);

export function getHomeRouteForRole(role) {
  switch (role) {
    case "PATIENT":
      return "/patient/dashboard";
    case "DOCTOR":
      return "/doctor/dashboard";
    case "ADMIN":
      return "/admin/dashboard";
    default:
      return "/";
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      try {
        await refreshAccessToken();
        const meRes = await apiClient.get("/auth/me/");
        if (active) {
          setUser(meRes.data);
        }
      } catch (err) {
        const status = err?.response?.status;
        if (status === 401 || status === 403) {
          setAccessToken(null);
          if (active) {
            setUser(null);
          }
        } else {
          // Network or transient server error: do not assume credentials are invalid,
          // but if we have no user in memory yet, ProtectedRoute will handle unauthenticated state.
          if (active) {
            setUser((prev) => prev ?? null);
          }
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    restoreSession();

    function handleForcedLogout() {
      setAccessToken(null);
      setUser(null);
    }
    window.addEventListener("auth:logout", handleForcedLogout);

    return () => {
      active = false;
      window.removeEventListener("auth:logout", handleForcedLogout);
    };
  }, []);

  async function login(email, password) {
    const res = await apiClient.post("/auth/login/", { email, password });
    setAccessToken(res.data.access);
    setUser(res.data.user);
    return res.data.user;
  }

  async function register(payload) {
    const res = await apiClient.post("/auth/register/", payload);
    setAccessToken(res.data.access);
    setUser(res.data.user);
    return res.data.user;
  }

  async function logout() {
    try {
      await apiClient.post("/auth/logout/");
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
