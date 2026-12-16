import { useCallback, useEffect, useState } from "react";
import {
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Stethoscope,
  Users,
  XCircle,
} from "lucide-react";
import apiClient from "../api/client";
import AdminHeader from "../components/admin/AdminHeader";
import AdminLayout from "../components/admin/AdminLayout";
import DataTable from "../components/admin/DataTable";
import DoctorApplicationDetails from "../components/admin/DoctorApplicationDetails";
import ErrorState from "../components/admin/ErrorState";
import LoadingState from "../components/admin/LoadingState";
import StatCard from "../components/admin/StatCard";
import StatusBadge from "../components/admin/StatusBadge";

export default function AdminDashboard() {
  const [section, setSection] = useState("overview");
  const [banner, setBanner] = useState("");

  // Overview stats
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState("");

  // Pending doctor applications & selected detail
  const [pendingDocs, setPendingDocs] = useState([]);
  const [reviewQuery, setReviewQuery] = useState("");
  const reviewRows = pendingDocs.filter(doc =>
    [doc.full_name, doc.specialization, doc.medical_registration_number, doc.email]
      .join(" ").toLowerCase().includes(reviewQuery.trim().toLowerCase())
  );
  const [pendingLoading, setPendingLoading] = useState(false);
  const [pendingError, setPendingError] = useState("");
  const [selectedDoctor, setSelectedDoctor] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // All doctors table
  const [doctorsData, setDoctorsData] = useState({ results: [], count: 0, page: 1, total_pages: 1 });
  const [doctorsLoading, setDoctorsLoading] = useState(false);
  const [doctorsError, setDoctorsError] = useState("");
  const [doctorsSearch, setDoctorsSearch] = useState("");
  const [doctorsStatus, setDoctorsStatus] = useState("");
  const [doctorsPage, setDoctorsPage] = useState(1);

  // Patients table
  const [patientsData, setPatientsData] = useState({ results: [], count: 0, page: 1, total_pages: 1 });
  const [patientsLoading, setPatientsLoading] = useState(false);
  const [patientsError, setPatientsError] = useState("");
  const [patientsSearch, setPatientsSearch] = useState("");
  const [patientsPage, setPatientsPage] = useState(1);

  // Consultations table
  const [consultationsData, setConsultationsData] = useState({ results: [], count: 0, page: 1, total_pages: 1 });
  const [consultationsLoading, setConsultationsLoading] = useState(false);
  const [consultationsError, setConsultationsError] = useState("");
  const [consultationsSearch, setConsultationsSearch] = useState("");
  const [consultationsStatus, setConsultationsStatus] = useState("");
  const [consultationsPage, setConsultationsPage] = useState(1);

  // Verification Audits table
  const [auditsData, setAuditsData] = useState({ results: [], count: 0, page: 1, total_pages: 1 });
  const [auditsLoading, setAuditsLoading] = useState(false);
  const [auditsError, setAuditsError] = useState("");
  const [auditsSearch, setAuditsSearch] = useState("");
  const [auditsStatus, setAuditsStatus] = useState("");
  const [auditsPage, setAuditsPage] = useState(1);

  const loadOverview = useCallback(async () => {
    setStatsLoading(true);
    setStatsError("");
    try {
      const res = await apiClient.get("/profiles/admin/overview/");
      setStats(res.data);
    } catch (err) {
      setStatsError(err.response?.data?.detail || "Failed to load platform overview.");
    } finally {
      setStatsLoading(false);
    }
  }, []);

  const loadPendingDoctors = useCallback(async () => {
    setPendingLoading(true);
    setPendingError("");
    try {
      const res = await apiClient.get("/profiles/admin/doctors/pending/");
      setPendingDocs(res.data || []);
    } catch (err) {
      setPendingError(err.response?.data?.detail || "Failed to load pending applications.");
    } finally {
      setPendingLoading(false);
    }
  }, []);

  const loadAllDoctors = useCallback(async () => {
    setDoctorsLoading(true);
    setDoctorsError("");
    try {
      const params = { page: doctorsPage };
      if (doctorsSearch.trim()) params.search = doctorsSearch.trim();
      if (doctorsStatus) params.status = doctorsStatus;
      const res = await apiClient.get("/profiles/admin/doctors/", { params });
      setDoctorsData(res.data);
    } catch (err) {
      setDoctorsError(err.response?.data?.detail || "Failed to load doctors.");
    } finally {
      setDoctorsLoading(false);
    }
  }, [doctorsPage, doctorsSearch, doctorsStatus]);

  const loadPatients = useCallback(async () => {
    setPatientsLoading(true);
    setPatientsError("");
    try {
      const params = { page: patientsPage };
      if (patientsSearch.trim()) params.search = patientsSearch.trim();
      const res = await apiClient.get("/profiles/admin/patients/", { params });
      setPatientsData(res.data);
    } catch (err) {
      setPatientsError(err.response?.data?.detail || "Failed to load patients.");
    } finally {
      setPatientsLoading(false);
    }
  }, [patientsPage, patientsSearch]);

  const loadConsultations = useCallback(async () => {
    setConsultationsLoading(true);
    setConsultationsError("");
    try {
      const params = { page: consultationsPage };
      if (consultationsSearch.trim()) params.search = consultationsSearch.trim();
      if (consultationsStatus) params.status = consultationsStatus;
      const res = await apiClient.get("/consultations/admin/list/", { params });
      setConsultationsData(res.data);
    } catch (err) {
      setConsultationsError(err.response?.data?.detail || "Failed to load consultations.");
    } finally {
      setConsultationsLoading(false);
    }
  }, [consultationsPage, consultationsSearch, consultationsStatus]);

  const loadAudits = useCallback(async () => {
    setAuditsLoading(true);
    setAuditsError("");
    try {
      const params = { page: auditsPage };
      if (auditsSearch.trim()) params.search = auditsSearch.trim();
      if (auditsStatus) params.status = auditsStatus;
      const res = await apiClient.get("/profiles/admin/audits/", { params });
      setAuditsData(res.data);
    } catch (err) {
      setAuditsError(err.response?.data?.detail || "Failed to load audit logs.");
    } finally {
      setAuditsLoading(false);
    }
  }, [auditsPage, auditsSearch, auditsStatus]);

  useEffect(() => {
    loadOverview();
    loadPendingDoctors();
  }, [loadOverview, loadPendingDoctors]);

  useEffect(() => {
    if (section === "doctors") loadAllDoctors();
    if (section === "patients") loadPatients();
    if (section === "consultations") loadConsultations();
    if (section === "audits") loadAudits();
  }, [section, loadAllDoctors, loadPatients, loadConsultations, loadAudits]);

  async function openDoctorDetail(doctorId) {
    setDetailLoading(true);
    setBanner("");
    try {
      const res = await apiClient.get(`/profiles/admin/doctors/${doctorId}/`);
      setSelectedDoctor(res.data);
    } catch (err) {
      setPendingError(err.response?.data?.detail || "Unable to load doctor application.");
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleDecisionComplete(message) {
    setBanner(message);
    setSelectedDoctor(null);
    await Promise.all([loadOverview(), loadPendingDoctors(), loadAllDoctors()]);
  }

  return (
    <AdminLayout
      activeSection={section}
      onSelectSection={(sec) => {
        setSection(sec);
        setSelectedDoctor(null);
        setBanner("");
      }}
      pendingCount={stats?.pending_doctors ?? pendingDocs.length}
    >
      {banner && (
        <div className="mb-5 rounded-xl border border-teal-200 bg-teal-50 p-3.5 text-sm font-medium text-teal-900">
          {banner}
        </div>
      )}

      {section === "overview" && (
        <div>
          <AdminHeader
            title="Platform overview"
            subtitle="Patient activity, appointments and doctor approvals"
            action={<button className="btn text-sm" onClick={() => { loadOverview(); loadPendingDoctors(); }}>Refresh</button>}
          />

          {statsLoading ? (
            <LoadingState message="Loading platform metrics..." />
          ) : statsError ? (
            <ErrorState message={statsError} onRetry={loadOverview} />
          ) : (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                <StatCard label="Total Patients" value={stats.total_patients} icon={Users} accent />
                <StatCard label="Total Doctors" value={stats.total_doctors} icon={Stethoscope} />
                <StatCard label="Approved Doctors" value={stats.approved_doctors} icon={CheckCircle2} />
                <StatCard label="Rejected Doctors" value={stats.rejected_doctors} icon={XCircle} />
                <StatCard label="Total Consultations" value={stats.total_consultations} icon={Calendar} />
                <StatCard label="Pending Consultations" value={stats.pending_consultations} icon={Clock} />
              </div>

              <div className="rounded-2xl border border-teal-200 bg-teal-50 p-6">
                <ClipboardCheck className="text-teal-700 mb-3" />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      Doctor verification
                    </h2>
                    <p className="text-xs text-slate-500">
                      {stats.pending_doctors} {stats.pending_doctors === 1 ? "application" : "applications"} awaiting review
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSection("verification")}
                    className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                  >
                    Review Applications
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {section === "verification" && (
        <div>
          <AdminHeader
            title="Doctor verification"
            action={!selectedDoctor && <button className="btn text-sm" onClick={loadPendingDoctors}>Refresh queue</button>}
            subtitle="Review submitted medical credentials and private supporting documents."
          />

          {detailLoading ? (
            <LoadingState message="Loading application details..." />
          ) : selectedDoctor ? (
            <DoctorApplicationDetails
              doctor={selectedDoctor}
              onBack={() => setSelectedDoctor(null)}
              onDecisionComplete={handleDecisionComplete}
            />
          ) : (
            <DataTable
              rows={reviewRows}
              search={reviewQuery}
              onSearchChange={setReviewQuery}
              searchPlaceholder="Name, specialty, email or registration"
              loading={pendingLoading}
              error={pendingError}
              onRetry={loadPendingDoctors}
              emptyMessage={reviewQuery ? "No matching applications." : "No pending doctor verification applications."}
              onRowClick={(row) => openDoctorDetail(row.id)}
              columns={[
                { key: "full_name", label: "Doctor" },
                { key: "email", label: "Email" },
                { key: "specialization", label: "Specialization" },
                { key: "qualification", label: "Qualification" },
                { key: "medical_registration_number", label: "Reg. Number" },
                { key: "registration_council", label: "Council" },
                {
                  key: "years_of_experience",
                  label: "Exp.",
                  render: (r) => `${r.years_of_experience} yrs`,
                },
                { key: "document_count", label: "Docs" },
                {
                  key: "action",
                  label: "Review",
                  render: (r) => (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        openDoctorDetail(r.id);
                      }}
                      className="rounded-md bg-teal-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800"
                    >
                      Open
                    </button>
                  ),
                },
              ]}
            />
          )}
        </div>
      )}

      {section === "doctors" && (
        <div>
          <AdminHeader
            title="All Doctors"
            subtitle="Browse all registered doctor profiles and inspect verification statuses."
          />

          {detailLoading ? (
            <LoadingState message="Loading doctor details..." />
          ) : selectedDoctor ? (
            <DoctorApplicationDetails
              doctor={selectedDoctor}
              onBack={() => setSelectedDoctor(null)}
              onDecisionComplete={handleDecisionComplete}
            />
          ) : (
            <DataTable
              rows={doctorsData.results}
              loading={doctorsLoading}
              error={doctorsError}
              onRetry={loadAllDoctors}
              emptyMessage="No doctor profiles found."
              search={doctorsSearch}
              onSearchChange={(val) => {
                setDoctorsSearch(val);
                setDoctorsPage(1);
              }}
              searchPlaceholder="Search name, email, specialization, or reg. no..."
              filterValue={doctorsStatus}
              onFilterChange={(val) => {
                setDoctorsStatus(val);
                setDoctorsPage(1);
              }}
              filterOptions={[
                { value: "", label: "All Statuses" },
                { value: "PENDING", label: "Pending" },
                { value: "APPROVED", label: "Approved" },
                { value: "REJECTED", label: "Rejected" },
              ]}
              page={doctorsData.page}
              totalPages={doctorsData.total_pages}
              totalCount={doctorsData.count}
              onPageChange={setDoctorsPage}
              onRowClick={(row) => openDoctorDetail(row.id)}
              columns={[
                { key: "full_name", label: "Doctor" },
                { key: "email", label: "Email" },
                { key: "specialization", label: "Specialization" },
                { key: "medical_registration_number", label: "Reg. Number" },
                {
                  key: "verification_status",
                  label: "Status",
                  render: (r) => <StatusBadge status={r.verification_status} />,
                },
              ]}
            />
          )}
        </div>
      )}

      {section === "patients" && (
        <div>
          <AdminHeader
            title="Registered Patients"
            subtitle="View registered patient accounts and profile completion status."
          />
          <DataTable
            rows={patientsData.results}
            loading={patientsLoading}
            error={patientsError}
            onRetry={loadPatients}
            emptyMessage="No patients found."
            search={patientsSearch}
            onSearchChange={(val) => {
              setPatientsSearch(val);
              setPatientsPage(1);
            }}
            searchPlaceholder="Search patient name, username, or email..."
            page={patientsData.page}
            totalPages={patientsData.total_pages}
            totalCount={patientsData.count}
            onPageChange={setPatientsPage}
            columns={[
              { key: "full_name", label: "Name" },
              { key: "username", label: "Username" },
              { key: "email", label: "Email" },
              {
                key: "has_profile",
                label: "Profile",
                render: (r) => (r.has_profile ? "Complete" : "Incomplete"),
              },
              {
                key: "is_active",
                label: "Account",
                render: (r) => <StatusBadge status={r.is_active ? "ACTIVE" : "INACTIVE"} />,
              },
              {
                key: "date_joined",
                label: "Joined",
                render: (r) => new Date(r.date_joined).toLocaleDateString(),
              },
            ]}
          />
        </div>
      )}

      {section === "consultations" && (
        <div>
          <AdminHeader
            title="Consultations Activity"
            subtitle="Monitor consultation requests and booking statuses across the platform."
          />
          <DataTable
            rows={consultationsData.results}
            loading={consultationsLoading}
            error={consultationsError}
            onRetry={loadConsultations}
            emptyMessage="No consultations found."
            search={consultationsSearch}
            onSearchChange={(val) => {
              setConsultationsSearch(val);
              setConsultationsPage(1);
            }}
            searchPlaceholder="Search patient or doctor..."
            filterValue={consultationsStatus}
            onFilterChange={(val) => {
              setConsultationsStatus(val);
              setConsultationsPage(1);
            }}
            filterOptions={[
              { value: "", label: "All Statuses" },
              { value: "PENDING", label: "Pending" },
              { value: "ACCEPTED", label: "Accepted" },
              { value: "DECLINED", label: "Declined" },
              { value: "CANCELLED", label: "Cancelled" },
              { value: "COMPLETED", label: "Completed" },
            ]}
            page={consultationsData.page}
            totalPages={consultationsData.total_pages}
            totalCount={consultationsData.count}
            onPageChange={setConsultationsPage}
            columns={[
              { key: "patient_name", label: "Patient" },
              { key: "doctor_name", label: "Doctor" },
              { key: "doctor_specialization", label: "Specialization" },
              {
                key: "slot_start_time",
                label: "Scheduled Time",
                render: (r) => new Date(r.slot_start_time).toLocaleString(),
              },
              {
                key: "status",
                label: "Status",
                render: (r) => <StatusBadge status={r.status} />,
              },
            ]}
          />
        </div>
      )}

      {section === "audits" && (
        <div>
          <AdminHeader
            title="Verification Audit Logs"
            subtitle="Immutable history of doctor verification decisions and administrator actions."
          />
          <DataTable
            rows={auditsData.results}
            loading={auditsLoading}
            error={auditsError}
            onRetry={loadAudits}
            emptyMessage="No verification audit logs found."
            search={auditsSearch}
            onSearchChange={(val) => {
              setAuditsSearch(val);
              setAuditsPage(1);
            }}
            searchPlaceholder="Search doctor or reviewing admin..."
            filterValue={auditsStatus}
            onFilterChange={(val) => {
              setAuditsStatus(val);
              setAuditsPage(1);
            }}
            filterOptions={[
              { value: "", label: "All Actions" },
              { value: "APPROVED", label: "Approved" },
              { value: "REJECTED", label: "Rejected" },
              { value: "PENDING", label: "Returned to Pending" },
            ]}
            page={auditsData.page}
            totalPages={auditsData.total_pages}
            totalCount={auditsData.count}
            onPageChange={setAuditsPage}
            columns={[
              { key: "doctor_name", label: "Doctor" },
              {
                key: "transition",
                label: "Action",
                render: (r) => (
                  <span className="font-medium">
                    {r.previous_status} → <StatusBadge status={r.new_status} />
                  </span>
                ),
              },
              {
                key: "reviewed_by_email",
                label: "Reviewed By",
                render: (r) => r.reviewed_by_email || "System",
              },
              { key: "reason", label: "Reason / Notes" },
              {
                key: "created_at",
                label: "Timestamp",
                render: (r) => new Date(r.created_at).toLocaleString(),
              },
            ]}
          />
        </div>
      )}
    </AdminLayout>
  );
}
