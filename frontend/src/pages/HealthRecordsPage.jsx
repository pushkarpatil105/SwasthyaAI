import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  AlertCircle,
  ClipboardList,
  Download,
  FileText,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import apiClient from "../api/client";

const RECORD_TYPES = [
  { value: "LAB_REPORT", label: "Lab Report" },
  { value: "PRESCRIPTION", label: "Prescription" },
  { value: "DIAGNOSIS", label: "Diagnosis" },
  { value: "VACCINATION", label: "Vaccination" },
  { value: "DISCHARGE_SUMMARY", label: "Discharge Summary" },
  { value: "MEDICAL_CERTIFICATE", label: "Medical Certificate" },
  { value: "OTHER", label: "Other" },
];

const EMPTY_FORM = {
  title: "",
  record_type: "LAB_REPORT",
  record_date: "",
  healthcare_provider: "",
  description: "",
};

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;

function formatApiError(data) {
  if (!data) return "Request failed. Please check your inputs.";
  if (typeof data.detail === "string") return data.detail;
  return Object.entries(data)
    .map(([field, val]) => `${field}: ${Array.isArray(val) ? val.join(" ") : val}`)
    .join(" | ");
}

function recordTypeLabel(val) {
  return RECORD_TYPES.find((t) => t.value === val)?.label || val;
}

export default function HealthRecordsPage() {
  const initialRecord = useRef(useLocation().state?.recordId);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Filters (server-side)
  const [search, setSearch] = useState("");
  const [filterType, setFilterType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  // Selected record for detail view
  const [selected, setSelected] = useState(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);

  // Add / Edit form
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formFile, setFormFile] = useState(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  // Attachment upload inside detail view
  const [detailFile, setDetailFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [detailError, setDetailError] = useState("");

  const fetchRecords = useCallback(async (signal) => {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (search.trim()) params.search = search.trim();
      if (filterType) params.record_type = filterType;
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const res = await apiClient.get("/health-records/", { params, signal });
      if (signal?.aborted) return;
      setRecords(res.data || []);
      if (initialRecord.current) {
        setSelected(res.data.find(r => r.id === initialRecord.current) || null);
        initialRecord.current = null;
      }
    } catch (err) {
      if (!signal?.aborted) setError(formatApiError(err.response?.data));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [search, filterType, dateFrom, dateTo]);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => fetchRecords(controller.signal), search ? 250 : 0);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [fetchRecords]);

  async function refreshSelected(recordId) {
    const res = await apiClient.get(`/health-records/${recordId}/`);
    setSelected(res.data);
  }

  function openCreateForm() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormFile(null);
    setFormError("");
    setShowForm(true);
  }

  function openEditForm(record) {
    setEditingId(record.id);
    setForm({
      title: record.title || "",
      record_type: record.record_type || "LAB_REPORT",
      record_date: record.record_date || "",
      healthcare_provider: record.healthcare_provider || "",
      description: record.description || "",
    });
    setFormFile(null);
    setFormError("");
    setShowForm(true);
  }

  async function handleFormSubmit(e) {
    e.preventDefault();
    setFormError("");

    if (formFile && formFile.size > MAX_FILE_SIZE_BYTES) {
      setFormError("Attachment exceeds the maximum allowed size of 10 MB.");
      return;
    }

    setSaving(true);
    try {
      let savedRecord;
      if (editingId) {
        const res = await apiClient.patch(`/health-records/${editingId}/`, form);
        savedRecord = res.data;
      } else {
        const res = await apiClient.post("/health-records/", form);
        savedRecord = res.data;
        // An attachment retry must update the record that was already created.
        setEditingId(savedRecord.id);
      }

      if (formFile) {
        const fd = new FormData();
        fd.append("file", formFile);
        await apiClient.post(`/health-records/${savedRecord.id}/attachments/`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        });
      }

      setShowForm(false);
      await fetchRecords();
      await refreshSelected(savedRecord.id);
    } catch (err) {
      setFormError(formatApiError(err.response?.data));
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteRecord(recordId) {
    setDetailError("");
    try {
      await apiClient.delete(`/health-records/${recordId}/`);
      setConfirmDeleteId(null);
      if (selected?.id === recordId) {
        setSelected(null);
      }
      await fetchRecords();
    } catch (err) {
      setDetailError(formatApiError(err.response?.data));
    }
  }

  async function handleDetailUpload(e) {
    e.preventDefault();
    setDetailError("");
    if (!detailFile) {
      setDetailError("Please select a PDF, JPG, or PNG file (max 10 MB).");
      return;
    }
    if (detailFile.size > MAX_FILE_SIZE_BYTES) {
      setDetailError("Attachment exceeds the maximum allowed size of 10 MB.");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", detailFile);
      await apiClient.post(`/health-records/${selected.id}/attachments/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setDetailFile(null);
      e.target.reset();
      await refreshSelected(selected.id);
      await fetchRecords();
    } catch (err) {
      setDetailError(formatApiError(err.response?.data));
    } finally {
      setUploading(false);
    }
  }

  async function handleDownloadAttachment(att) {
    setDetailError("");
    try {
      const res = await apiClient.get(`/health-records/attachments/${att.id}/download/`, {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(res.data);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", att.original_filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      setDetailError("Unable to download attachment.");
    }
  }

  async function handleDeleteAttachment(attId) {
    setDetailError("");
    try {
      await apiClient.delete(`/health-records/attachments/${attId}/`);
      await refreshSelected(selected.id);
      await fetchRecords();
    } catch (err) {
      setDetailError(formatApiError(err.response?.data));
    }
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <ClipboardList className="h-6 w-6 text-teal-700" />
            <h1 className="text-2xl font-bold text-slate-900">Health records</h1>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Your private reports, prescriptions and documents.{" "}
            <Link to="/patient/screening" className="text-teal-700 font-semibold">View saved symptom checks →</Link>
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
        <Link className="btn outline-btn" to="/patient/reports">Analyse report</Link>
        <button
          type="button"
          onClick={openCreateForm}
          className="btn"
        >
          <Plus className="h-4 w-4" />
          Add Record
        </button>
        </div>
      </div>

      {/* Search & Filter Bar */}
      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-4">
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search title or provider..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
          >
            <option value="">All Record Types</option>
            {RECORD_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="From date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
          />

          <input
            type="date"
            aria-label="To date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
          />
        </div>
      </section>

      {/* Add / Edit Form */}
      {showForm && (
        <section className="mb-6 rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="text-base font-semibold text-slate-900">
            {editingId ? "Edit Health Record" : "Add Health Record"}
          </h2>

          {formError && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{formError}</span>
            </div>
          )}

          <form onSubmit={handleFormSubmit} className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700">Title</label>
                <input
                  type="text"
                  required
                  value={form.title}
                  onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Record type</label>
                <select
                  value={form.record_type}
                  onChange={(e) => setForm((p) => ({ ...p, record_type: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                >
                  {RECORD_TYPES.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Record date</label>
                <input
                  type="date"
                  required
                  value={form.record_date}
                  onChange={(e) => setForm((p) => ({ ...p, record_date: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Healthcare provider (optional)
                </label>
                <input
                  type="text"
                  value={form.healthcare_provider}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, healthcare_provider: e.target.value }))
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Description (optional)
              </label>
              <textarea
                rows={2}
                value={form.description}
                onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Attach document (optional, PDF/JPG/PNG, max 10 MB)
              </label>
              <input
                type="file"
                accept=".pdf,.jpg,.jpeg,.png"
                onChange={(e) => setFormFile(e.target.files?.[0] || null)}
                className="mt-1 block w-full text-sm text-slate-700 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
              />
            </div>

            <div className="flex gap-3">
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
              >
                {saving ? "Saving..." : editingId ? "Save Changes" : "Create Record"}
              </button>
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Records List + Detail Split */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 text-base font-semibold text-slate-900">Records</h2>

          {loading ? (
            <p className="text-sm text-slate-600">Loading health records...</p>
          ) : error ? (
            <p className="text-sm text-red-700">{error}</p>
          ) : records.length === 0 ? (
            <p className="text-sm text-slate-500">
              No health records found. Click &ldquo;Add Record&rdquo; to create your first
              entry.
            </p>
          ) : (
            <div className="space-y-2.5">
              {records.map((rec) => (
                <button
                  key={rec.id}
                  type="button"
                  onClick={() => {
                    setSelected(rec);
                    setConfirmDeleteId(null);
                    setDetailError("");
                  }}
                  className={`w-full rounded-lg border p-3.5 text-left transition ${
                    selected?.id === rec.id
                      ? "border-teal-700 bg-teal-50"
                      : "border-slate-200 bg-slate-50 hover:bg-slate-100"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{rec.title}</span>
                    <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-medium text-slate-700 border border-slate-200">
                      {recordTypeLabel(rec.record_type)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Date: {rec.record_date}
                    {rec.healthcare_provider ? ` · ${rec.healthcare_provider}` : ""} ·{" "}
                    {rec.attachments?.length || 0} attachment(s)
                  </p>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5">
          {!selected ? (
            <p className="text-sm text-slate-500">
              Select a health record to view its details and attachments.
            </p>
          ) : (
            <div>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="inline-block rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
                    {recordTypeLabel(selected.record_type)}
                  </span>
                  <h2 className="mt-2 text-lg font-bold text-slate-900">{selected.title}</h2>
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => openEditForm(selected)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    Edit
                  </button>
                  {confirmDeleteId === selected.id ? (
                    <button
                      type="button"
                      onClick={() => handleDeleteRecord(selected.id)}
                      className="rounded-md bg-red-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
                    >
                      Confirm Delete
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(selected.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2.5 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  )}
                </div>
              </div>

              <div className="mt-4 space-y-1.5 text-sm text-slate-700">
                <p>
                  <strong>Date:</strong> {selected.record_date}
                </p>
                {selected.healthcare_provider && (
                  <p>
                    <strong>Provider:</strong> {selected.healthcare_provider}
                  </p>
                )}
                {selected.description && (
                  <p className="pt-1 text-slate-600 whitespace-pre-wrap break-words">{selected.description}</p>
                )}
              </div>

              {detailError && (
                <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-800">
                  {detailError}
                </div>
              )}

              <div className="mt-6 border-t border-slate-200 pt-4">
                <h3 className="text-sm font-semibold text-slate-900">Attachments</h3>

                <form onSubmit={handleDetailUpload} className="mt-3 flex flex-wrap gap-2">
                  <input
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png"
                    onChange={(e) => setDetailFile(e.target.files?.[0] || null)}
                    className="flex-1 text-xs text-slate-700 file:mr-2 file:rounded file:border file:border-slate-300 file:bg-slate-50 file:px-2.5 file:py-1 file:text-xs font-medium"
                  />
                  <button
                    type="submit"
                    disabled={uploading}
                    className="inline-flex items-center gap-1 rounded-md bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {uploading ? "Uploading..." : "Upload"}
                  </button>
                </form>

                <div className="mt-3 space-y-2">
                  {!selected.attachments || selected.attachments.length === 0 ? (
                    <p className="text-xs text-slate-500">No attachments uploaded.</p>
                  ) : (
                    selected.attachments.map((att) => (
                      <div
                        key={att.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                      >
                        <div className="flex items-center gap-2 truncate">
                          <FileText className="h-4 w-4 shrink-0 text-teal-700" />
                          <span className="truncate font-medium text-slate-900">
                            {att.original_filename}
                          </span>
                          <span className="text-slate-500">
                            ({(att.file_size / 1024).toFixed(1)} KB)
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <Link to="/patient/reports" state={{attachment:att.id}} className="font-bold text-teal-700 p-1">Analyse or share</Link>
                          <button
                            type="button"
                            onClick={() => handleDownloadAttachment(att)}
                            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-slate-700 hover:bg-slate-100"
                          >
                            <Download className="h-3 w-3" />
                            Download
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteAttachment(att.id)}
                            className="inline-flex items-center gap-1 rounded border border-red-200 bg-white px-2 py-1 text-red-700 hover:bg-red-50"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
