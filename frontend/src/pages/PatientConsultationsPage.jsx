import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Calendar, XCircle } from "lucide-react";
import apiClient from "../api/client";
import { useNotifications } from "../context/NotificationContext";

function formatApiError(data) {
  if (!data) return "Request failed.";
  if (typeof data.detail === "string") return data.detail;
  return JSON.stringify(data);
}

function StatusBadge({ status }) {
  const styles = {
    PENDING: "border-amber-200 bg-amber-50 text-amber-800",
    ACCEPTED: "border-teal-200 bg-teal-50 text-teal-800",
    DECLINED: "border-red-200 bg-red-50 text-red-800",
    CANCELLED: "border-slate-200 bg-slate-100 text-slate-700",
    COMPLETED: "border-blue-200 bg-blue-50 text-blue-800",
  };
  return (
    <span
      className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
        styles[status] || "border-slate-200 bg-slate-100 text-slate-700"
      }`}
    >
      {status}
    </span>
  );
}

export default function PatientConsultationsPage() {
  const { consultationRefreshTick, clearIncomingCall } = useNotifications();
  const [busyId, setBusyId] = useState(null);
  const [consultations, setConsultations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  async function loadConsultations() {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get("/consultations/");
      setConsultations(res.data || []);
    } catch (err) {
      setError(formatApiError(err.response?.data));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadConsultations();
  }, [consultationRefreshTick]);

  async function handleCancel(id) {
    if (!window.confirm("Cancel this consultation? This ends any active call and stops report access. You will need a new booking to call again.")) return;
    setBusyId(id);
    setActionError("");
    try {
      await apiClient.post(`/consultations/${id}/cancel/`);
      await loadConsultations();
    } catch (err) {
      setActionError(formatApiError(err.response?.data));
    } finally {
      setBusyId(null);
    }
  }

  async function endActiveCall(visit) {
    setBusyId(visit.id);
    setActionError("");
    try {
      await apiClient.post(`/consultations/${visit.id}/call/${visit.active_call_id}/transition/`, { action: "end" });
      clearIncomingCall(visit.active_call_id);
      await loadConsultations();
    } catch (err) {
      setActionError(formatApiError(err.response?.data));
    } finally {
      setBusyId(null);
    }
  }

  const upcoming = consultations.filter((c) => ["PENDING", "ACCEPTED"].includes(c.status));
  const past = consultations.filter((c) => !["PENDING", "ACCEPTED"].includes(c.status));

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <Calendar className="h-6 w-6 text-teal-700" />
            <h1 className="text-2xl font-bold text-slate-900">My Consultations</h1>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Track your consultation requests, scheduled slots, and past bookings.
          </p>
        </div>

        <Link
          to="/patient/doctors"
          className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
        >
          Book Consultation
        </Link>
      </div>

      {actionError && (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {loading ? (
        <p className="text-sm text-slate-600">Loading consultations...</p>
      ) : error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      ) : (
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-base font-semibold text-slate-900">
              Upcoming &amp; Pending ({upcoming.length})
            </h2>
            {upcoming.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
                No upcoming consultations.
              </div>
            ) : (
              <div className="space-y-3">
                {upcoming.map((c) => (
                  <div
                    key={c.id}
                    className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div>
                      <div className="flex items-center gap-2.5">
                        <h3 className="font-semibold text-slate-900">{c.doctor_name}</h3>
                        <StatusBadge status={c.status} />
                      </div>
                      <p className="text-xs text-slate-500">{c.doctor_specialization}</p>
                      <p className="mt-1.5 text-sm text-slate-700">
                        {new Date(c.slot_start_time).toLocaleString()} –{" "}
                        {new Date(c.slot_end_time).toLocaleTimeString()}
                      </p>
                      {c.reason && (
                        <p className="mt-1 text-xs text-slate-600">Reason: {c.reason}</p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {c.status === "ACCEPTED" && (
                        <Link
                          to={`/consultations/${c.id}/call`}
                          className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                        >
                          Video Call
                        </Link>
                      )}
                      {c.status === "ACCEPTED" && c.active_call_id && (
                        <button type="button" disabled={busyId !== null} onClick={() => endActiveCall(c)}
                          className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700">
                          End active call
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busyId !== null}
                        onClick={() => handleCancel(c.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Cancel consultation
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold text-slate-900">
              Past &amp; Closed ({past.length})
            </h2>
            {past.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
                No past consultations.
              </div>
            ) : (
              <div className="space-y-3">
                {past.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex items-center gap-2.5">
                      <h3 className="font-semibold text-slate-900">{c.doctor_name}</h3>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="mt-1 text-sm text-slate-700">
                      {new Date(c.slot_start_time).toLocaleString()}
                    </p>
                    {c.doctor_response_note && (
                      <p className="mt-1 text-xs text-slate-600">
                        Doctor note: {c.doctor_response_note}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </main>
  );
}
