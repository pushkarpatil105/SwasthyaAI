import { useState } from "react";
import { ArrowLeft, CheckCircle2, XCircle } from "lucide-react";
import apiClient from "../../api/client";
import ConfirmationDialog from "./ConfirmationDialog";
import DocumentViewer from "./DocumentViewer";
import ErrorState from "./ErrorState";
import StatusBadge from "./StatusBadge";

export default function DoctorApplicationDetails({ doctor, onBack, onDecisionComplete }) {
  const [confirmApproveOpen, setConfirmApproveOpen] = useState(false);
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectionReason, setRejectionReason] = useState("");
  const [approvalNotes, setApprovalNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleApprove() {
    setError("");
    setSubmitting(true);
    try {
      await apiClient.post(`/profiles/admin/doctors/${doctor.id}/approve/`, {
        notes: approvalNotes.trim(),
      });
      setConfirmApproveOpen(false);
      await onDecisionComplete("Doctor application approved.");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to approve doctor.");
      setConfirmApproveOpen(false);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReject(e) {
    e.preventDefault();
    const trimmed = rejectionReason.trim();
    if (trimmed.length < 5) {
      setError("Please provide a clear rejection reason (at least 5 characters).");
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      await apiClient.post(`/profiles/admin/doctors/${doctor.id}/reject/`, {
        reason: trimmed,
      });
      setRejectOpen(false);
      setRejectionReason("");
      await onDecisionComplete("Doctor application rejected.");
    } catch (err) {
      setError(err.response?.data?.reason?.[0] || err.response?.data?.detail || "Failed to reject doctor.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to List
        </button>

        <StatusBadge status={doctor.verification_status} />
      </div>

      {error && <ErrorState message={error} />}

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-lg font-bold text-slate-900">{doctor.full_name}</h2>
        <p className="text-sm text-slate-600">{doctor.email} · @{doctor.username}</p>

        <div className="mt-5 grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <span className="block text-xs text-slate-500">Specialization</span>
            <span className="font-medium text-slate-900">{doctor.specialization}</span>
          </div>
          <div>
            <span className="block text-xs text-slate-500">Qualification</span>
            <span className="font-medium text-slate-900">{doctor.qualification}</span>
          </div>
          <div>
            <span className="block text-xs text-slate-500">Experience</span>
            <span className="font-medium text-slate-900">{doctor.years_of_experience} years</span>
          </div>
          <div>
            <span className="block text-xs text-slate-500">Registration Number</span>
            <span className="font-medium text-slate-900">{doctor.medical_registration_number}</span>
          </div>
          <div>
            <span className="block text-xs text-slate-500">Registration Council</span>
            <span className="font-medium text-slate-900">{doctor.registration_council}</span>
          </div>
          <div>
            <span className="block text-xs text-slate-500">Phone</span>
            <span className="font-medium text-slate-900">{doctor.phone_number}</span>
          </div>
        </div>

        {doctor.professional_bio && (
          <div className="mt-4 border-t border-slate-100 pt-4 text-sm text-slate-700">
            <span className="block text-xs font-semibold text-slate-500">Professional Bio</span>
            <p className="mt-1">{doctor.professional_bio}</p>
          </div>
        )}

        {doctor.verification_status === "REJECTED" && doctor.rejection_reason && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3.5 text-sm text-red-900">
            <span className="font-semibold">Previous Rejection Reason: </span>
            {doctor.rejection_reason}
          </div>
        )}

        <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-200 pt-5">
          <button
            type="button"
            onClick={() => setConfirmApproveOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
          >
            <CheckCircle2 className="h-4 w-4" />
            Approve Doctor
          </button>
          <button
            type="button"
            onClick={() => setRejectOpen((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-4 py-2 text-xs font-semibold text-red-700 hover:bg-red-50"
          >
            <XCircle className="h-4 w-4" />
            Reject Doctor
          </button>
        </div>

        {rejectOpen && (
          <form onSubmit={handleReject} className="mt-4 space-y-3 rounded-lg border border-red-200 bg-red-50/50 p-4">
            <label className="block text-xs font-semibold text-slate-800">
              Rejection Reason (mandatory)
            </label>
            <textarea
              rows={3}
              required
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              placeholder="Explain clearly what needs correction (e.g., blurry registration certificate)..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-red-600 focus:outline-none"
            />
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-60"
              >
                {submitting ? "Rejecting..." : "Confirm Rejection"}
              </button>
              <button
                type="button"
                onClick={() => setRejectOpen(false)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
            </div>
          </form>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h3 className="mb-3 text-base font-semibold text-slate-900">
          Verification Documents ({doctor.documents?.length || 0})
        </h3>
        <DocumentViewer doctorId={doctor.id} documents={doctor.documents} />
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h3 className="mb-3 text-base font-semibold text-slate-900">
          Verification Audit History
        </h3>
        {!doctor.verification_audits || doctor.verification_audits.length === 0 ? (
          <p className="text-sm text-slate-500">No verification actions recorded yet.</p>
        ) : (
          <div className="space-y-2 text-xs">
            {doctor.verification_audits.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5"
              >
                <div>
                  <span className="font-semibold text-slate-900">
                    {a.previous_status} → {a.new_status}
                  </span>
                  {a.reason && <p className="mt-0.5 text-slate-600">{a.reason}</p>}
                </div>
                <div className="text-right text-slate-500">
                  <p>{a.reviewed_by_email || "System"}</p>
                  <p>{new Date(a.created_at).toLocaleString()}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <ConfirmationDialog
        open={confirmApproveOpen}
        title="Approve Doctor Application"
        message={`Approve ${doctor.full_name} (${doctor.medical_registration_number}) for consultation privileges?`}
        confirmLabel="Approve"
        loading={submitting}
        onConfirm={handleApprove}
        onCancel={() => setConfirmApproveOpen(false)}
      />
    </div>
  );
}
