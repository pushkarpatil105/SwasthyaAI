import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, LogIn } from "lucide-react";
import { getHomeRouteForRole, useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const { state } = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(email, password);
      const next = user.role === "PATIENT" && state?.from?.startsWith("/patient/") ? state.from : getHomeRouteForRole(user.role);
      navigate(next, { replace: true });
    } catch (err) {
      const data = err.response?.data;
      const msg =
        data?.non_field_errors?.[0] ||
        data?.detail ||
        (err.response ? "Invalid email or password." : "Cannot reach the server. Please try again.");
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <div className="rounded-xl border border-slate-200 bg-white p-7">
        <div className="flex items-center gap-2.5">
          <LogIn className="h-5 w-5 text-teal-700" />
          <h1 className="text-xl font-bold text-slate-900">Welcome back</h1>
        </div>
        <p className="mt-2 text-sm text-slate-600">
          {state?.from?.startsWith("/patient/") ? "Sign in or create a patient account to continue." : "Sign in to your SwasthyaAI account."}
        </p>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="email" className="block text-xs font-medium text-slate-700">Email address</label>
            <input
              id="email" autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-medium text-slate-700">Password</label>
            <input
              id="password" autoComplete="current-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="mt-5 border-t border-slate-200 pt-4 text-center text-sm text-slate-600">
          Need an account?{" "}
          <Link to="/register/patient" state={state} className="font-semibold text-teal-700 hover:underline">
            Patient
          </Link>{" "}
          or{" "}
          <Link to="/register/doctor" className="font-semibold text-teal-700 hover:underline">
            Doctor
          </Link>
        </div>
      </div>
    </main>
  );
}
