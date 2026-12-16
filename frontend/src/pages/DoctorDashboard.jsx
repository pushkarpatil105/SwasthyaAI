import VisitSummary from "../components/VisitSummary";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  Clock,
  FileText,
  Stethoscope,
  XCircle,
} from "lucide-react";
import apiClient from "../api/client";

export default function DoctorDashboard() {
  const [doctorData, setDoctorData] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadDashboard() {
      try {
        const [profRes, docsRes] = await Promise.all([
          apiClient.get("/profiles/doctor/"),
          apiClient.get("/profiles/doctor/documents/"),
        ]);
        if (!active) return;
        setDoctorData(profRes.data);
        setDocuments(docsRes.data || []);
      } catch (err) {
        if (active) {
          const msg =
            err.response?.data?.detail ||
            "Unable to load your doctor dashboard. Please try again.";
          setError(msg);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }
    loadDashboard();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-12 text-sm text-slate-600">
        Loading doctor dashboard...
      </main>
    );
  }

  if (error) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-12">
        <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-semibold">Error loading dashboard</p>
            <p className="mt-1">{error}</p>
          </div>
        </div>
      </main>
    );
  }

  const account = doctorData?.account;
  const profile = doctorData?.profile;
  const displayName =
    profile?.full_name ||
    [account?.first_name, account?.last_name].filter(Boolean).join(" ") ||
    account?.username;

  // Missing doctor profile state
  if (!profile) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex items-center gap-2.5">
            <Stethoscope className="h-6 w-6 text-teal-700" />
            <h1 className="text-2xl font-bold text-slate-900">Welcome, {displayName}</h1>
          </div>
          <p className="mt-2 text-sm text-slate-600">
            Your doctor profile has not been submitted yet. Please complete your
            professional credentials and upload verification documents to begin review.
          </p>
          <div className="mt-5">
            <Link
              to="/doctor/profile"
              className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
            >
              Complete Doctor Profile
            </Link>
          </div>
        </section>
      </main>
    );
  }

  const status = profile.verification_status;

  // A. Pending verification view
  if (status === "PENDING") {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
                <Clock className="h-3.5 w-3.5" />
                Verification Status: PENDING
              </span>
              <h1 className="mt-3 text-2xl font-bold text-slate-900">
                Welcome, {displayName}
              </h1>
            </div>
            <Link
              to="/doctor/profile"
              className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
            >
              Review Profile &amp; Documents
            </Link>
          </div>

          <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            Your profile and supporting documents are currently awaiting administrator
            review. Consultation management and patient features remain locked until
            approval.
          </div>

          <div className="mt-6 grid gap-4 text-sm sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-medium text-slate-500">Submitted Credentials</p>
              <p className="mt-1 font-semibold text-slate-900">{profile.specialization}</p>
              <p className="text-slate-700">{profile.qualification}</p>
              <p className="mt-1 text-xs text-slate-500">
                Reg. No: {profile.medical_registration_number} ({profile.registration_council})
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-medium text-slate-500">Submitted Documents</p>
              <p className="mt-1 font-semibold text-slate-900">
                {documents.length} document(s) uploaded
              </p>
              <ul className="mt-2 space-y-1 text-xs text-slate-600">
                {documents.map((d) => (
                  <li key={d.id} className="flex items-center gap-1.5">
                    <FileText className="h-3.5 w-3.5 text-teal-700" />
                    <span>{d.original_filename}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      </main>
    );
  }

  // B. Rejected verification view
  if (status === "REJECTED") {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-semibold text-red-800">
                <XCircle className="h-3.5 w-3.5" />
                Verification Status: REJECTED
              </span>
              <h1 className="mt-3 text-2xl font-bold text-slate-900">
                Welcome, {displayName}
              </h1>
            </div>
            <Link
              to="/doctor/profile"
              className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
            >
              Edit Profile &amp; Resubmit
            </Link>
          </div>

          <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900">
            <p className="font-semibold">Rejection Reason</p>
            <p className="mt-1">{profile.rejection_reason || "No reason provided."}</p>
            <p className="mt-2 text-xs text-red-700">
              Please update your credentials or upload clearer supporting documents on
              your profile page to resubmit for verification.
            </p>
          </div>
        </section>
      </main>
    );
  }

  return (
    <main className="wrap py-10">
      <div className="flex flex-wrap gap-4 items-center justify-between">
        <div>
          <p className="flex items-center gap-2 text-emerald-700 font-semibold text-sm"><CheckCircle2 size={17}/> Verified doctor</p>
          <h1 className="font-bold mt-2">Welcome, {displayName}</h1>
          <p className="mt-1 text-slate-600">{profile.specialization} · {profile.qualification} · {profile.years_of_experience} years of experience</p>
        </div>
        <Link to="/doctor/availability" className="btn"><CalendarClock size={19}/> Manage availability</Link>
      </div>
      <div className="mt-8 grid gap-5 lg:grid-cols-[2fr_1fr] items-start">
        <VisitSummary doctor/>
        <aside className="panel space-y-4">
          <h2>Practice details</h2>
          <p>{profile.registration_council} · {profile.medical_registration_number}</p>
          <p className="text-slate-600 text-sm">Patients can see your open times and recent online activity. Only accepted bookings can join a video call.</p>
          <Link to="/doctor/profile" className="font-bold text-teal-700 inline-block">Edit profile →</Link>
        </aside>
      </div>
    </main>
  );
}
