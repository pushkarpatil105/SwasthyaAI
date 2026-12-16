import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, User } from "lucide-react";
import apiClient from "../api/client";

const EMPTY_FORM = {
  full_name: "",
  date_of_birth: "",
  gender: "PREFER_NOT_TO_SAY",
  phone_number: "",
  address: "",
  emergency_contact_name: "",
  emergency_contact_phone: "",
};

function formatApiError(data) {
  if (!data) return "Could not save profile. Please check your inputs.";
  if (typeof data.detail === "string") return data.detail;
  return Object.entries(data)
    .map(([field, val]) => `${field}: ${Array.isArray(val) ? val.join(" ") : val}`)
    .join(" | ");
}

export default function PatientProfilePage() {
  const [account, setAccount] = useState(null);
  const [hasProfile, setHasProfile] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    async function fetchProfile() {
      try {
        const res = await apiClient.get("/profiles/patient/");
        if (!active) return;
        setAccount(res.data.account);
        if (res.data.profile) {
          setHasProfile(true);
          setForm({
            full_name: res.data.profile.full_name || "",
            date_of_birth: res.data.profile.date_of_birth || "",
            gender: res.data.profile.gender || "PREFER_NOT_TO_SAY",
            phone_number: res.data.profile.phone_number || "",
            address: res.data.profile.address || "",
            emergency_contact_name: res.data.profile.emergency_contact_name || "",
            emergency_contact_phone: res.data.profile.emergency_contact_phone || "",
          });
        }
      } catch (err) {
        if (active) setError(formatApiError(err.response?.data));
      } finally {
        if (active) setLoading(false);
      }
    }
    fetchProfile();
    return () => {
      active = false;
    };
  }, []);

  function handleChange(e) {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const res = await apiClient.patch("/profiles/patient/", form);
      setAccount(res.data.account);
      setHasProfile(true);
      setSuccess(
        hasProfile
          ? "Patient profile updated successfully."
          : "Patient profile created successfully."
      );
    } catch (err) {
      setError(formatApiError(err.response?.data));
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-12 text-sm text-slate-600">
        Loading patient profile...
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <div className="flex items-center gap-2.5">
          <User className="h-6 w-6 text-teal-700" />
          <h1 className="text-2xl font-bold text-slate-900">
            {hasProfile ? "Patient Profile" : "Complete Your Patient Profile"}
          </h1>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Manage your personal contact and emergency details.
        </p>
      </div>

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
              <span className="block text-xs text-slate-500">Role</span>
              <span className="font-medium text-slate-900">{account.role}</span>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6">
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

        <form onSubmit={handleSubmit} className="space-y-4">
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
              <label className="block text-xs font-medium text-slate-700">Date of birth</label>
              <input
                name="date_of_birth"
                type="date"
                required
                value={form.date_of_birth}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Gender</label>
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
                placeholder="+919876543210"
                value={form.phone_number}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Address</label>
            <textarea
              name="address"
              rows={2}
              required
              value={form.address}
              onChange={handleChange}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Emergency contact name
              </label>
              <input
                name="emergency_contact_name"
                type="text"
                required
                value={form.emergency_contact_name}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Emergency contact phone
              </label>
              <input
                name="emergency_contact_phone"
                type="tel"
                required
                value={form.emergency_contact_phone}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
              />
            </div>
          </div>

          <div className="pt-2">
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {saving ? "Saving..." : hasProfile ? "Save Changes" : "Create Profile"}
            </button>
          </div>
        </form>
      </section>
    </main>
  );
}
