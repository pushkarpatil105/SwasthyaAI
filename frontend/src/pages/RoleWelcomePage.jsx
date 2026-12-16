import { CheckCircle2, Clock } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function RoleWelcomePage() {
  const { user } = useAuth();

  if (!user) return null;

  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <div className="rounded-xl border border-slate-200 bg-white p-8">
        <span className="inline-block rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800 border border-teal-100">
          Authenticated Session ({user.role})
        </span>
        <h1 className="mt-3 text-2xl font-bold text-slate-900">
          Welcome, {user.first_name} {user.last_name}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Signed in as <span className="font-medium text-slate-800">{user.email}</span>
        </p>

        <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
          {user.role === "DOCTOR" && !user.is_verified ? (
            <div className="flex items-start gap-2.5 text-amber-800">
              <Clock className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <p className="font-semibold">Pending Administrator Verification</p>
                <p className="mt-1 text-slate-600">
                  Your doctor account is registered and authenticated. Consultation
                  privileges will be enabled after verification in Phase 2.
                </p>
              </div>
            </div>
          ) : (
            <div className="flex items-start gap-2.5 text-teal-800">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <p className="font-semibold">Account Active</p>
                <p className="mt-1 text-slate-600">
                  Phase 1 authentication is active. Role-specific dashboards, symptom
                  screening, and consultation features will be added in upcoming phases.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
