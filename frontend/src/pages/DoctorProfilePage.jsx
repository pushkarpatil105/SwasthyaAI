import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Download,
  FileText,
  Stethoscope,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import apiClient from "../api/client";

const EMPTY_FORM = {
  full_name: "",
  gender: "PREFER_NOT_TO_SAY",
  phone_number: "",
  specialization: "",
  qualification: "",
  medical_registration_number: "",
  registration_council: "",
  years_of_experience: 0,
  professional_bio: "",
};

function formatApiError(data) {
  if (!data) return "Request failed. Please check your inputs.";
  if (typeof data.detail === "string") return data.detail;
  return Object.entries(data)
    .map(([field, val]) => `${field}: ${Array.isArray(val) ? val.join(" ") : val}`)
    .join(" | ");
}

function StatusBadge({ status }) {
  if (status === "APPROVED") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Approved
      </span>
    );
  }
  if (status === "REJECTED") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-semibold text-red-800">
        <XCircle className="h-3.5 w-3.5" />
        Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
      <Clock className="h-3.5 w-3.5" />
      Pending Review
    </span>
  );
}

export default function DoctorProfilePage() {
  const [account, setAccount] = useState(null);
  const [profileMeta, setProfileMeta] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [documents, setDocuments] = useState([]);
  const [docType, setDocType] = useState("MEDICAL_LICENSE");
  const [docFile, setDocFile] = useState(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [docError, setDocError] = useState("");

  async function loadAll() {
    const [profRes, docsRes] = await Promise.all([
      apiClient.get("/profiles/doctor/"),
      apiClient.get("/profiles/doctor/documents/"),
    ]);
    setAccount(profRes.data.account);
    setDocuments(docsRes.data || []);
    if (profRes.data.profile) {
      const p = profRes.data.profile;
      setProfileMeta(p);
      setForm({
        full_name: p.full_name || "",
        gender: p.gender || "PREFER_NOT_TO_SAY",
        phone_number: p.phone_number || "",
        specialization: p.specialization || "",
        qualification: p.qualification || "",
        medical_registration_number: p.medical_registration_number || "",
        registration_council: p.registration_council || "",
        years_of_experience: p.years_of_experience ?? 0,
        professional_bio: p.professional_bio || "",
      });
    }
  }

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await loadAll();
      } catch (err) {
        if (active) setError(formatApiError(err.response?.data));
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: name === "years_of_experience" ? Number(value) : value,
    }));
  }

  async function handleProfileSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const res = await apiClient.patch("/profiles/doctor/", form);
      setAccount(res.data.account);
      setProfileMeta(res.data.profile);
      setSuccess(
        profileMeta
          ? "Doctor profile saved."
          : "Doctor profile created and submitted for verification."
      );
    } catch (err) {
      setError(formatApiError(err.response?.data));
    } finally {
      setSaving(false);
    }
  }

  async function handleDocumentUpload(e) {
    e.preventDefault();
    setDocError("");
    if (!docFile) {
      setDocError("Please select a PDF, JPG, or PNG file (max 5 MB).");
      return;
    }
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("document_type", docType);
      formData.append("file", docFile);
      await apiClient.post("/profiles/doctor/documents/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setDocFile(null);
      e.target.reset();
      const docsRes = await apiClient.get("/profiles/doctor/documents/");
      setDocuments(docsRes.data || []);
    } catch (err) {
      setDocError(formatApiError(err.response?.data));
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteDoc(docId) {
    setDocError("");
    try {
      await apiClient.delete(`/profiles/doctor/documents/${docId}/`);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      setDocError(formatApiError(err.response?.data));
    }
  }

  async function handleDownloadDoc(doc) {
    setDocError("");
    try {
      const res = await apiClient.get(`/profiles/doctor/documents/${doc.id}/download/`, {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(res.data);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", doc.original_filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      setDocError("Unable to download document.");
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-12 text-sm text-slate-600">
        Loading doctor profile...
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <Stethoscope className="h-6 w-6 text-teal-700" />
            <h1 className="text-2xl font-bold text-slate-900">
              {profileMeta ? "Doctor Profile & Verification" : "Create Doctor Profile"}
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Submit your medical credentials and supporting documents for administrator review.
          </p>
        </div>
        {profileMeta && <StatusBadge status={profileMeta.verification_status} />}
      </div>

      {profileMeta?.verification_status === "REJECTED" && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          <p className="font-semibold">Application Rejected</p>
          <p className="mt-1">{profileMeta.rejection_reason}</p>
          <p className="mt-2 text-xs text-red-700">
            Update your details below and save to resubmit your application for review.
          </p>
        </div>
      )}

      {profileMeta?.verification_status === "APPROVED" && (
        <div className="mb-6 rounded-xl border border-teal-200 bg-teal-50 p-4 text-sm text-teal-900">
          Your credentials are approved. Note: editing specialization, qualification, registration
          number, or council will return your profile to Pending Review.
        </div>
      )}

      {account && (
        <section className="mb-6 rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-800">Account Information</h2>
          <div className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
            <div>
              <span className="block text-xs text-slate-500">Username</span>
              <span className="font-medium text-slate-900">{account.username}</span>
            </div>
            <div>
              <span className="block text-xs text-slate-500">Email</span>
              <span className="font-medium text-slate-900">{account.email}</span>
            </div>
            <div>
              <span className="block text-xs text-slate-500">Consultation Eligible</span>
              <span className="font-medium text-slate-900">
                {account.is_verified ? "Yes" : "Pending Verification"}
              </span>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="mb-4 text-base font-semibold text-slate-900">Professional Credentials</h2>

        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {success && (
          <div className="mb-4 flex items-start gap-2 rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-800">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleProfileSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Full name</label>
              <input
                name="full_name"
                type="text"
                required
                value={form.full_name}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Gender (optional)</label>
              <select
                name="gender"
                value={form.gender}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              >
                <option value="MALE">Male</option>
                <option value="FEMALE">Female</option>
                <option value="OTHER">Other</option>
                <option value="PREFER_NOT_TO_SAY">Prefer not to say</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Phone number</label>
              <input
                name="phone_number"
                type="tel"
                required
                value={form.phone_number}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Specialization</label>
              <input
                name="specialization"
                type="text"
                required
                value={form.specialization}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Qualification</label>
              <input
                name="qualification"
                type="text"
                required
                placeholder="e.g. MBBS, MD"
                value={form.qualification}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Years of experience
              </label>
              <input
                name="years_of_experience"
                type="number"
                min={0}
                max={70}
                required
                value={form.years_of_experience}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Medical registration number
              </label>
              <input
                name="medical_registration_number"
                type="text"
                required
                value={form.medical_registration_number}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Registration council
              </label>
              <input
                name="registration_council"
                type="text"
                required
                value={form.registration_council}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Professional bio</label>
            <textarea
              name="professional_bio"
              rows={3}
              value={form.professional_bio}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {saving
              ? "Saving..."
              : profileMeta?.verification_status === "REJECTED"
                ? "Resubmit for Verification"
                : profileMeta
                  ? "Save Profile"
                  : "Submit Profile"}
          </button>
        </form>
      </section>

      <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">Verification Documents</h2>
        <p className="mt-1 text-xs text-slate-600">
          Upload supporting PDF, JPG, or PNG files (maximum 5 MB per file). Files are stored
          privately and accessible only to you and verifying administrators.
        </p>

        {!profileMeta && (
          <p className="mt-3 text-sm text-amber-800">
            Save your doctor profile above before uploading documents.
          </p>
        )}

        {docError && (
          <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{docError}</span>
          </div>
        )}

        {profileMeta && (
          <form onSubmit={handleDocumentUpload} className="mt-4 flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Document type</label>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              >
                <option value="MEDICAL_LICENSE">Medical Registration / License</option>
                <option value="DEGREE_CERTIFICATE">Medical Degree Certificate</option>
                <option value="GOVERNMENT_ID">Government Photo ID</option>
                <option value="OTHER">Other Supporting Document</option>
              </select>
            </div>

            <div className="flex-1 min-w-[200px]">
              <label className="block text-xs font-medium text-slate-700">File (PDF/JPG/PNG)</label>
              <input
                type="file"
                accept=".pdf,.jpg,.jpeg,.png"
                onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                className="mt-1 block w-full text-sm text-slate-700 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
              />
            </div>

            <button
              type="submit"
              disabled={uploading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              <Upload className="h-4 w-4" />
              {uploading ? "Uploading..." : "Upload"}
            </button>
          </form>
        )}

        <div className="mt-5 space-y-2.5">
          {documents.length === 0 ? (
            <p className="text-sm text-slate-500">No verification documents uploaded yet.</p>
          ) : (
            documents.map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm"
              >
                <div className="flex items-center gap-2.5">
                  <FileText className="h-4 w-4 text-teal-700" />
                  <div>
                    <p className="font-medium text-slate-900">{doc.original_filename}</p>
                    <p className="text-xs text-slate-500">
                      {doc.document_type} · {(doc.file_size / 1024).toFixed(1)} KB ·{" "}
                      {doc.verification_status}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleDownloadDoc(doc)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </button>
                  {doc.verification_status === "PENDING" && (
                    <button
                      type="button"
                      onClick={() => handleDeleteDoc(doc.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </section>
    </main>
  );
}
