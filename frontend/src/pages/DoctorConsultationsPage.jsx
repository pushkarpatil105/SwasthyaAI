import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, ClipboardList, XCircle } from "lucide-react";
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

export default function DoctorConsultationsPage() {
  const { consultationRefreshTick } = useNotifications();
  const [pendingQueue, setPendingQueue] = useState([]);
  const [consultations, setConsultations] = useState([]);
  const [shares, setShares] = useState([]);
  const [fileError, setFileError] = useState("");
  async function refreshShares() {
    try {
      setShares((await apiClient.get("/screening/shares/")).data);
      setFileError("");
    } catch {
      setShares([]);
      setFileError("Could not check shared reports.");
    }
  }

  async function downloadReport(share) {
    try {
      const response = await apiClient.get("/screening/shares/" + share.id + "/download/", {responseType:"blob"});
      const link = document.createElement("a");
      link.href = URL.createObjectURL(response.data);
      link.download = share.name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 15000);
      setFileError("");
    } catch {
      setFileError("Report unavailable. The patient may have revoked access.");
    }
  }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [finishing, setFinishing] = useState(null);
  const [summary, setSummary] = useState("");
  const [saving, setSaving] = useState(false);
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15000);
    return () => clearInterval(timer);
  }, []);

  async function loadConsultations() {
    setLoading(true);
    setError("");
    try {
      const [queueRes, allRes] = await Promise.all([
        apiClient.get("/consultations/queue/"),
        apiClient.get("/consultations/"),
      ]);
      setPendingQueue(queueRes.data || []);
      setConsultations(allRes.data || []);
    } catch (err) {
      setError(formatApiError(err.response?.data));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadConsultations();
    refreshShares();
  }, [consultationRefreshTick]);

  async function handleAction(id, action, body = {}) {
    setActionError("");
    setSaving(true);
    try {
      await apiClient.post(`/consultations/${id}/${action}/`, body);
      if (action === "complete") {
        setFinishing(null);
        setSummary("");
      }
      await loadConsultations();
    } catch (err) {
      setActionError(formatApiError(err.response?.data));
    } finally {
      setSaving(false);
    }
  }

  const pending = pendingQueue;
  const accepted = consultations.filter((c) => c.status === "ACCEPTED");
  const past = consultations.filter((c) => !["PENDING", "ACCEPTED"].includes(c.status));

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <div className="flex items-center gap-2.5">
          <ClipboardList className="h-6 w-6 text-teal-700" />
          <h1 className="text-2xl font-bold text-slate-900">Doctor Consultations</h1>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Review incoming consultation requests and manage accepted appointments.
        </p>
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
              Incoming Pending Requests ({pending.length})
            </h2>
            {pending.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
                No pending consultation requests.
              </div>
            ) : (
              <div className="space-y-3">
                {pending.map((c) => (
                  <div
                    key={c.id}
                    className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div>
                      <div className="flex items-center gap-2.5">
                        <h3 className="font-semibold text-slate-900">{c.patient_name}</h3>
                        <StatusBadge status={c.status} />
                      </div>
                      <p className="mt-1 text-sm text-slate-700">
                        Requested: {new Date(c.slot_start_time).toLocaleString()} –{" "}
                        {new Date(c.slot_end_time).toLocaleTimeString()}
                      </p>
                      {c.reason && (
                        <p className="mt-1 text-xs text-slate-600">Reason: {c.reason}</p>
                      )}
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleAction(c.id, "accept")}
                        className="inline-flex items-center gap-1 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Accept
                      </button>
                      <button
                        type="button"
                        onClick={() => handleAction(c.id, "decline")}
                        className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Decline
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold text-slate-900">
              Accepted Consultations ({accepted.length})
            </h2>
            {accepted.length > 0 && <button className="text-sm text-teal-700 mb-3" onClick={refreshShares}>Refresh shared reports</button>}
            {fileError && <p role="alert" className="text-sm text-red-700">{fileError}</p>}
            {accepted.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
                No accepted consultations.
              </div>
            ) : (
              <div className="space-y-3">
                {accepted.map((c) => {
                  const canComplete = now >= Date.parse(c.slot_end_time);
                  return (
                    <div
                      key={c.id}
                      className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5"
                    >
                      <div>
                        <div className="flex items-center gap-2.5">
                          <h3 className="font-semibold text-slate-900">{c.patient_name}</h3>
                          <StatusBadge status={c.status} />
                        </div>
                        <p className="mt-1 text-sm text-slate-700">
                          {new Date(c.slot_start_time).toLocaleString()} –{" "}
                          {new Date(c.slot_end_time).toLocaleTimeString()}
                        </p>
                      </div>

                      {c.reason && <p className="text-sm text-slate-600 break-words min-w-0">{c.reason}</p>}
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/consultations/${c.id}/call`}
                          className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                        >
                          Video Call
                        </Link>
                        {canComplete && (
                          <button
                            type="button"
                            disabled={saving || finishing !== null}
                            onClick={() => setFinishing(c.id)}
                            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            Finish visit
                          </button>
                        )}
                      </div>
                      {shares.filter(share => share.visit === c.id).map(share =>
                        <button key={share.id} className="w-full text-left text-sm break-words text-teal-700 border-t pt-3" onClick={() => downloadReport(share)}>
                          Download patient report · {share.name}
                        </button>)}
                      {finishing === c.id && <form className="w-full border-t pt-4" onSubmit={e => {
                        e.preventDefault();
                        handleAction(c.id, "complete", { summary });
                      }}>
                        <label className="block font-semibold">Visit summary for {c.patient_name} (optional)
                          <textarea rows={5} maxLength={4000} value={summary} disabled={saving}
                            className="block w-full border rounded-xl p-3 my-2 text-sm font-normal"
                            placeholder="Your assessment, tests discussed and follow-up plan"
                            onChange={e => setSummary(e.target.value)}/>
                        </label>
                        <p className="text-sm text-slate-600 mb-4">The patient can edit or remove this copy in Health records. Check the patient and text before completing the visit.</p>
                        <div className="flex flex-wrap gap-3">
                          <button className="btn" disabled={saving}>{summary.trim() ? "Send summary and complete" : "Complete without summary"}</button>
                          <button type="button" className="btn outline-btn" disabled={saving} onClick={() => { setFinishing(null); setSummary(""); }}>Cancel</button>
                        </div>
                      </form>}
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold text-slate-900">
              Past Consultations ({past.length})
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
                      <h3 className="font-semibold text-slate-900">{c.patient_name}</h3>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="mt-1 text-sm text-slate-700">
                      {new Date(c.slot_start_time).toLocaleString()}
                    </p>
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
