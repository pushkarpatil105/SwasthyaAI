import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, Stethoscope, UserPlus } from "lucide-react";
import { getHomeRouteForRole, useAuth } from "../context/AuthContext";

function formatApiErrors(data) {
  if (!data) return "Registration failed. Please check your details.";
  if (typeof data.detail === "string") return data.detail;
  const messages = [];
  for (const [field, val] of Object.entries(data)) {
    const text = Array.isArray(val) ? val.join(" ") : String(val);
    messages.push(`${field}: ${text}`);
  }
  return messages.join(" | ");
}

export default function RegisterPage({ role = "PATIENT" }) {
  const isDoctor = role === "DOCTOR";
  const { register } = useAuth();
  const navigate = useNavigate();
  const { state } = useLocation();

  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    username: "",
    email: "",
    password: "",
    password_confirm: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function handleChange(e) {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (form.password !== form.password_confirm) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const user = await register({ ...form, role });
      navigate(!isDoctor && state?.from?.startsWith("/patient/") ? state.from : getHomeRouteForRole(user.role), { replace: true });
    } catch (err) {
      setError(formatApiErrors(err.response?.data));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <div className="rounded-xl border border-slate-200 bg-white p-7">
        <div className="flex items-center gap-2.5">
          {isDoctor ? (
            <Stethoscope className="h-5 w-5 text-teal-700" />
          ) : (
            <UserPlus className="h-5 w-5 text-teal-700" />
          )}
          <h1 className="text-xl font-bold text-slate-900">
            {isDoctor ? "Doctor Registration" : "Patient Registration"}
          </h1>
        </div>

        <p className="mt-2 text-sm text-slate-600">
          {isDoctor
            ? "Create a volunteer doctor account. Consultation privileges require administrator verification."
            : "Create your patient account to access health screening and consultation services."}
        </p>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="first_name" className="block text-xs font-medium text-slate-700">First name</label>
              <input
                id="first_name" name="first_name"
                type="text"
                required
                value={form.first_name}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="last_name" className="block text-xs font-medium text-slate-700">Last name</label>
              <input
                id="last_name" name="last_name"
                type="text"
                required
                value={form.last_name}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="username" className="block text-xs font-medium text-slate-700">Username</label>
            <input
              id="username" name="username"
              type="text"
              required
              value={form.username}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="email" className="block text-xs font-medium text-slate-700">Email address</label>
            <input
              id="email" name="email"
              type="email"
              required
              value={form.email}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-medium text-slate-700">Password</label>
            <input
              id="password" name="password"
              type="password"
              required
              value={form.password}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="password_confirm" className="block text-xs font-medium text-slate-700">Confirm password</label>
            <input
              id="password_confirm" name="password_confirm"
              type="password"
              required
              value={form.password_confirm}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {submitting
              ? "Creating account..."
              : isDoctor
                ? "Register as Doctor"
                : "Register as Patient"}
          </button>
        </form>

        <div className="mt-5 border-t border-slate-200 pt-4 text-center text-sm text-slate-600">
          Already have an account?{" "}
          <Link to="/login" state={state} className="font-semibold text-teal-700 hover:underline">
            Sign in
          </Link>
        </div>
      </div>
    </main>
  );
}
