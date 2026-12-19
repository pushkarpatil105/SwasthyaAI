import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Award,
  Calendar,
  CheckCircle2,
  Clock,
  ShieldCheck,
  Stethoscope,
} from "lucide-react";
import apiClient from "../api/client";
import PatientsSeen from "../components/PatientsSeen";

function formatApiError(data) {
  if (!data) return "Request failed. Please try again.";
  if (typeof data.detail === "string") return data.detail;
  return Object.entries(data)
    .map(([field, val]) => `${field}: ${Array.isArray(val) ? val.join(" ") : val}`)
    .join(" | ");
}

function getInitials(name) {
  if (!name) return "DR";
  const parts = name.replace(/^Dr\.?\s+/i, "").trim().split(/\s+/);
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("") || "DR";
}

export default function DoctorDetailPage() {
  const { doctorId } = useParams();
  const [doctor, setDoctor] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedSlot, setSelectedSlot] = useState(null);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [bookingError, setBookingError] = useState("");
  const [bookingSuccess, setBookingSuccess] = useState(null);

  const fetchDoctor = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/consultations/doctors/${doctorId}/`);
      setDoctor(res.data);
    } catch (err) {
      if (err.response?.status === 404) {
        setError("This doctor profile was not found or is not currently available for booking.");
      } else {
        setError(formatApiError(err.response?.data));
      }
    } finally {
      setLoading(false);
    }
  }, [doctorId]);

  useEffect(() => {
    fetchDoctor();
  }, [fetchDoctor]);

  const openSlots = (doctor?.upcoming_slots || []).filter(
    (slot) => slot.status === "OPEN" && new Date(slot.start_time) > new Date()
  );

  async function handleConfirmBooking(e) {
    e.preventDefault();
    if (!selectedSlot) return;
    setBookingError("");
    setBookingSuccess(null);
    setSubmitting(true);
    try {
      const res = await apiClient.post("/consultations/", {
        slot_id: selectedSlot.id,
        reason: reason.trim(),
      });
      setBookingSuccess(res.data);
      setSelectedSlot(null);
      setReason("");
      await fetchDoctor();
    } catch (err) {
      setBookingError(formatApiError(err.response?.data));
      await fetchDoctor();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/patient/doctors"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-teal-700 hover:text-teal-800"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Find Doctors
        </Link>

        <Link
          to="/patient/consultations"
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          My Consultations
        </Link>
      </div>

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
          Loading doctor profile and available slots...
        </div>
      ) : error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-800">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">Unable to Load Doctor Profile</p>
              <p className="mt-1">{error}</p>
            </div>
          </div>
        </div>
      ) : doctor ? (
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="flex flex-wrap items-start gap-5">
              <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xl font-bold text-teal-800 border border-teal-200">
                {getInitials(doctor.full_name)}
              </div>

              <div className="flex-1 min-w-[min(100%,240px)]">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-2xl font-bold text-slate-900">{doctor.full_name}</h1>
                  <span className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    Verified Doctor
                  </span>
                  {doctor.recently_online && <span className="text-emerald-700 text-sm font-semibold">● Recently online</span>}
                </div>

                <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-teal-800">
                  <Stethoscope className="h-4 w-4" />
                  {doctor.specialization}
                </p>

                <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1.5">
                    <Award className="h-4 w-4 text-slate-400" />
                    {doctor.qualification}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-4 w-4 text-slate-400" />
                    {doctor.years_of_experience} years of experience
                  </span>
                  <PatientsSeen count={doctor.patients_seen} visits={doctor.completed_visits} />
                </div>

                {doctor.professional_bio && (
                  <div className="mt-4 border-t border-slate-100 pt-4">
                    <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      About
                    </h2>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-700">
                      {doctor.professional_bio}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </section>

          {bookingSuccess && (
            <div className="rounded-xl border border-teal-200 bg-teal-50 p-5 text-sm text-teal-900">
              <div className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" />
                <div>
                  <p className="font-semibold">Consultation Request Submitted</p>
                  <p className="mt-1">
                    Reference #{bookingSuccess.id.slice(0, 8)} · Status:{" "}
                    <strong>{bookingSuccess.status}</strong>. Once the doctor accepts your request,
                    you can join the video consultation from My Consultations.
                  </p>
                  <Link
                    to="/patient/consultations"
                    className="mt-3 inline-block rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                  >
                    Go to My Consultations
                  </Link>
                </div>
              </div>
            </div>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
                  <Calendar className="h-5 w-5 text-teal-700" />
                  Available Appointment Slots
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Select an open time slot below to request a consultation.
                </p>
              </div>
              <span className="text-xs font-medium text-slate-500">
                {openSlots.length} open {openSlots.length === 1 ? "slot" : "slots"}
              </span>
            </div>

            {openSlots.length === 0 ? (
              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-5 text-sm text-slate-600">
                No upcoming open slots are currently available for this doctor. Please check back
                later or browse other verified doctors.
              </div>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {openSlots.map((slot) => {
                  const isSelected = selectedSlot?.id === slot.id;
                  const start = new Date(slot.start_time);
                  const end = new Date(slot.end_time);
                  return (
                    <button
                      key={slot.id}
                      type="button"
                      onClick={() => {
                        setSelectedSlot(slot);
                        setBookingError("");
                        setBookingSuccess(null);
                      }}
                      className={`rounded-lg border p-3.5 text-left transition ${
                        isSelected
                          ? "border-teal-700 bg-teal-50 ring-2 ring-teal-700/20"
                          : "border-slate-200 bg-white hover:border-teal-600 hover:bg-slate-50"
                      }`}
                    >
                      <p className="text-xs font-semibold text-slate-900">
                        {start.toLocaleDateString([], {
                          weekday: "short",
                          month: "short",
                          day: "numeric",
                          year: "numeric",
                        })}
                      </p>
                      <p className="mt-1 text-sm font-medium text-teal-800">
                        {start.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} –{" "}
                        {end.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}

            {selectedSlot && (
              <form
                onSubmit={handleConfirmBooking}
                className="mt-6 rounded-xl border border-teal-700 bg-slate-50 p-5 space-y-4"
              >
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Confirm Appointment Request
                  </h3>
                  <p className="mt-1 text-xs text-slate-600">
                    Selected slot: {new Date(selectedSlot.start_time).toLocaleString()} –{" "}
                    {new Date(selectedSlot.end_time).toLocaleTimeString()}
                  </p>
                </div>

                {bookingError && (
                  <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{bookingError}</span>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Reason for consultation (optional)
                  </label>
                  <textarea
                    rows={3}
                    maxLength={1000}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Briefly describe your symptoms, duration, or questions for the doctor..."
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  />
                </div>

                <div className="flex flex-wrap gap-3">
                  <button
                    type="submit"
                    disabled={submitting}
                    className="rounded-lg bg-teal-700 px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    {submitting ? "Submitting Booking..." : "Confirm Booking"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedSlot(null);
                      setBookingError("");
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </section>
        </div>
      ) : null}
    </main>
  );
}
