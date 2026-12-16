import { useEffect, useState } from "react";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import apiClient from "../api/client";
import { extractApiError } from "../utils/apiError";

const SLOT_SERVER_FALLBACK =
  "Unable to create availability slot due to a server error. Please try again or contact support.";

function toLocalDateAndTime(isoString) {
  const d = new Date(isoString);
  const pad = (n) => String(n).padStart(2, "0");
  const date = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const time = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  return { date, time };
}

function combineDateAndTimeToIso(dateStr, timeStr) {
  const dt = new Date(`${dateStr}T${timeStr}`);
  if (Number.isNaN(dt.getTime())) return null;
  return dt.toISOString();
}

function SlotBadge({ status }) {
  const styles = {
    OPEN: "border-teal-200 bg-teal-50 text-teal-800",
    HELD: "border-amber-200 bg-amber-50 text-amber-800",
    BOOKED: "border-blue-200 bg-blue-50 text-blue-800",
    CANCELLED: "border-slate-200 bg-slate-100 text-slate-700",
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

function getSlotLockReason(slot, isPast) {
  if (slot.status === "HELD") {
    return "A patient request is pending on this slot. Decline it in Consultations before modifying.";
  }
  if (slot.status === "BOOKED") {
    return "An accepted consultation is scheduled for this slot.";
  }
  if (isPast && slot.status === "OPEN") {
    return "Past slots cannot be edited.";
  }
  return "";
}

export default function DoctorAvailabilityPage() {
  const [slots, setSlots] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Create form state
  const [date, setDate] = useState("");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  // Edit modal state
  const [editingSlot, setEditingSlot] = useState(null);
  const [editDate, setEditDate] = useState("");
  const [editStartTime, setEditStartTime] = useState("");
  const [editEndTime, setEditEndTime] = useState("");
  const [editSaving, setEditSaving] = useState(false);
  const [editError, setEditError] = useState("");

  // Delete confirmation state
  const [deletingSlot, setDeletingSlot] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  async function loadSlots() {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get("/consultations/availability/");
      setSlots(res.data || []);
    } catch (err) {
      setError(extractApiError(err, "Unable to load availability slots. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSlots();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setFormError("");
    setSuccessMessage("");
    if (!date || !startTime || !endTime) {
      setFormError("Please select date, start time, and end time.");
      return;
    }
    const startIso = combineDateAndTimeToIso(date, startTime);
    const endIso = combineDateAndTimeToIso(date, endTime);
    if (!startIso || !endIso) {
      setFormError("Invalid date or time format.");
      return;
    }
    if (new Date(endIso) <= new Date(startIso)) {
      setFormError("End time must be after start time.");
      return;
    }
    setSaving(true);
    try {
      await apiClient.post("/consultations/availability/", {
        start_time: startIso,
        end_time: endIso,
      });
      setDate("");
      setStartTime("");
      setEndTime("");
      setSuccessMessage("Availability slot created.");
      await loadSlots();
    } catch (err) {
      setFormError(extractApiError(err, SLOT_SERVER_FALLBACK));
    } finally {
      setSaving(false);
    }
  }

  function openEditModal(slot) {
    const s = toLocalDateAndTime(slot.start_time);
    const e = toLocalDateAndTime(slot.end_time);
    setEditingSlot(slot);
    setEditDate(s.date);
    setEditStartTime(s.time);
    setEditEndTime(e.time);
    setEditError("");
  }

  async function handleEditSave(e) {
    e.preventDefault();
    if (!editingSlot) return;
    setEditError("");
    setSuccessMessage("");

    const startIso = combineDateAndTimeToIso(editDate, editStartTime);
    const endIso = combineDateAndTimeToIso(editDate, editEndTime);
    if (!startIso || !endIso) {
      setEditError("Invalid date or time format.");
      return;
    }
    if (new Date(endIso) <= new Date(startIso)) {
      setEditError("End time must be after start time.");
      return;
    }

    setEditSaving(true);
    try {
      await apiClient.patch(`/consultations/availability/${editingSlot.id}/`, {
        start_time: startIso,
        end_time: endIso,
      });
      setEditingSlot(null);
      setSuccessMessage("Availability slot updated.");
      await loadSlots();
    } catch (err) {
      setEditError(
        extractApiError(
          err,
          "Unable to update availability slot due to a server error. Please try again or contact support."
        )
      );
    } finally {
      setEditSaving(false);
    }
  }

  async function confirmDelete() {
    if (!deletingSlot) return;
    setFormError("");
    setSuccessMessage("");
    setDeleteBusy(true);
    try {
      const res = await apiClient.delete(`/consultations/availability/${deletingSlot.id}/`);
      setDeletingSlot(null);
      if (res.data?.detail) {
        setSuccessMessage(res.data.detail);
      } else {
        setSuccessMessage("Availability slot deleted.");
      }
      await loadSlots();
    } catch (err) {
      setDeletingSlot(null);
      setFormError(
        extractApiError(
          err,
          "Unable to delete availability slot due to a server error. Please try again or contact support."
        )
      );
    } finally {
      setDeleteBusy(false);
    }
  }

  const now = new Date();
  const upcomingSlots = slots.filter((s) => new Date(s.end_time) > now);
  const pastSlots = slots.filter((s) => new Date(s.end_time) <= now);

  function renderSlotRow(slot, isPast) {
    const canEdit = slot.status === "OPEN" && !isPast && new Date(slot.start_time) > now;
    const lockReason = getSlotLockReason(slot, isPast);

    return (
      <div
        key={slot.id}
        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm"
      >
        <div>
          <p className="font-medium text-slate-900">
            {new Date(slot.start_time).toLocaleDateString([], {
              weekday: "short",
              month: "short",
              day: "numeric",
              year: "numeric",
            })}{" "}
            ·{" "}
            {new Date(slot.start_time).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}{" "}
            –{" "}
            {new Date(slot.end_time).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </p>
          {lockReason && <p className="mt-0.5 text-xs text-slate-500">{lockReason}</p>}
        </div>

        <div className="flex items-center gap-2">
          <SlotBadge status={slot.status} />

          <button
            type="button"
            disabled={!canEdit}
            onClick={() => openEditModal(slot)}
            title={canEdit ? "Edit slot" : lockReason || "Cannot edit this slot"}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Pencil className="h-3.5 w-3.5" />
            Edit
          </button>

          <button
            type="button"
            onClick={() => setDeletingSlot(slot)}
            title="Delete slot"
            className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </button>
        </div>
      </div>
    );
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <div className="flex items-center gap-2.5">
          <CalendarClock className="h-6 w-6 text-teal-700" />
          <h1 className="text-2xl font-bold text-slate-900">Availability Management</h1>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Create, edit, and remove your consultation time slots.
        </p>
      </div>

      {successMessage && (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-teal-200 bg-teal-50 p-3.5 text-sm text-teal-900">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {formError && (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{formError}</span>
        </div>
      )}

      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">Add Availability Slot</h2>

        <form onSubmit={handleCreate} className="mt-4 grid gap-4 sm:grid-cols-4 sm:items-end">
          <div>
            <label className="block text-xs font-medium text-slate-700">Date</label>
            <input
              type="date"
              required
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Start time</label>
            <input
              type="time"
              required
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">End time</label>
            <input
              type="time"
              required
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            <Plus className="h-4 w-4" />
            {saving ? "Adding..." : "Add Slot"}
          </button>
        </form>
      </section>

      <div className="space-y-6">
        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="mb-4 text-base font-semibold text-slate-900">
            Upcoming Time Slots ({upcomingSlots.length})
          </h2>

          {loading ? (
            <p className="text-sm text-slate-600">Loading slots...</p>
          ) : error ? (
            <p className="text-sm text-red-700">{error}</p>
          ) : upcomingSlots.length === 0 ? (
            <p className="text-sm text-slate-500">No upcoming availability slots created yet.</p>
          ) : (
            <div className="space-y-2.5">
              {upcomingSlots.map((slot) => renderSlotRow(slot, false))}
            </div>
          )}
        </section>

        {pastSlots.length > 0 && (
          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <h2 className="mb-4 text-base font-semibold text-slate-900">
              Past Time Slots ({pastSlots.length})
            </h2>
            <div className="space-y-2.5">
              {pastSlots.map((slot) => renderSlotRow(slot, true))}
            </div>
          </section>
        )}
      </div>

      {editingSlot && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">Edit Availability Slot</h3>
              <button
                type="button"
                onClick={() => setEditingSlot(null)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {editError && (
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{editError}</span>
              </div>
            )}

            <form onSubmit={handleEditSave} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Date</label>
                <input
                  type="date"
                  required
                  value={editDate}
                  onChange={(e) => setEditDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700">Start time</label>
                  <input
                    type="time"
                    required
                    value={editStartTime}
                    onChange={(e) => setEditStartTime(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">End time</label>
                  <input
                    type="time"
                    required
                    value={editEndTime}
                    onChange={(e) => setEditEndTime(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingSlot(null)}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={editSaving}
                  className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                >
                  {editSaving ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {deletingSlot && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-slate-900">Delete Availability Slot?</h3>
              <SlotBadge status={deletingSlot.status} />
            </div>
            <p className="mt-2 text-sm text-slate-600">
              Are you sure you want to delete{" "}
              <strong>
                {new Date(deletingSlot.start_time).toLocaleString()} –{" "}
                {new Date(deletingSlot.end_time).toLocaleTimeString()}
              </strong>
              ?
            </p>
            {(deletingSlot.status === "HELD" || deletingSlot.status === "BOOKED") && (
              <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                {deletingSlot.status === "BOOKED"
                  ? "Warning: This slot has an accepted appointment. Deleting it will cancel the appointment, end any active call session, and notify the patient."
                  : "Warning: This slot has a pending consultation request. Deleting it will cancel the request and notify the patient."}
              </div>
            )}
            <div className="mt-5 flex justify-end gap-2.5">
              <button
                type="button"
                disabled={deleteBusy}
                onClick={() => setDeletingSlot(null)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Keep Slot
              </button>
              <button
                type="button"
                disabled={deleteBusy}
                onClick={confirmDelete}
                className="rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-60"
              >
                {deleteBusy ? "Deleting..." : "Confirm Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
