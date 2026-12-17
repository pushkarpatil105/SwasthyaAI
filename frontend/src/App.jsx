import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { NotificationProvider } from "./context/NotificationContext";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import PatientDashboard from "./pages/PatientDashboard";
import PatientProfilePage from "./pages/PatientProfilePage";
import DengueScreeningPage from "./pages/DengueScreeningPage";
import SymptomChecker from "./pages/SymptomChecker";
import HealthDashboard from "./pages/HealthDashboard";
import ReportAnalyser from "./pages/ReportAnalyser";
import HealthRecordsPage from "./pages/HealthRecordsPage";
import DoctorDiscoveryPage from "./pages/DoctorDiscoveryPage";
import DoctorDetailPage from "./pages/DoctorDetailPage";
import PatientConsultationsPage from "./pages/PatientConsultationsPage";
import DoctorDashboard from "./pages/DoctorDashboard";
import DoctorProfilePage from "./pages/DoctorProfilePage";
import DoctorAvailabilityPage from "./pages/DoctorAvailabilityPage";
import DoctorConsultationsPage from "./pages/DoctorConsultationsPage";
import ConsultationCallPage from "./pages/ConsultationCallPage";
import AdminDashboard from "./pages/AdminDashboard";
import RegisterPage from "./pages/RegisterPage";
import RoleWelcomePage from "./pages/RoleWelcomePage";
import UnauthorizedPage from "./pages/UnauthorizedPage";

const HealthChatbot = lazy(() => import("./components/HealthChatbot"));

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <NotificationProvider>
          <div className="min-h-screen bg-slate-50 text-slate-900">
          <Navbar />
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register/patient" element={<RegisterPage role="PATIENT" />} />
            <Route path="/register/doctor" element={<RegisterPage role="DOCTOR" />} />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />

            <Route
              path="/patient/dashboard"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <PatientDashboard />
                </ProtectedRoute>
              }
            />
            <Route path="/patient/health" element={
              <ProtectedRoute allowedRoles={["PATIENT"]}><HealthDashboard /></ProtectedRoute>
            }/>
            <Route path="/patient/reports" element={
              <ProtectedRoute allowedRoles={["PATIENT"]}><ReportAnalyser /></ProtectedRoute>
            }/>
            <Route path="/patient/screening" element={
              <ProtectedRoute allowedRoles={["PATIENT"]}><SymptomChecker /></ProtectedRoute>
            } />
            <Route
              path="/patient/screening/dengue"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <DengueScreeningPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/health-records"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <HealthRecordsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/doctors"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <DoctorDiscoveryPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/doctors/:doctorId"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <DoctorDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/consultations"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <PatientConsultationsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/dashboard"
              element={
                <ProtectedRoute allowedRoles={["DOCTOR"]}>
                  <DoctorDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/profile"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <PatientProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/profile"
              element={
                <ProtectedRoute allowedRoles={["DOCTOR"]}>
                  <DoctorProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/availability"
              element={
                <ProtectedRoute allowedRoles={["DOCTOR"]}>
                  <DoctorAvailabilityPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/consultations"
              element={
                <ProtectedRoute allowedRoles={["DOCTOR"]}>
                  <DoctorConsultationsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/consultations/:consultationId/call"
              element={
                <ProtectedRoute allowedRoles={["PATIENT", "DOCTOR"]}>
                  <ConsultationCallPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/welcome"
              element={
                <ProtectedRoute allowedRoles={["PATIENT"]}>
                  <RoleWelcomePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/welcome"
              element={
                <ProtectedRoute allowedRoles={["DOCTOR"]}>
                  <RoleWelcomePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/dashboard"
              element={
                <ProtectedRoute allowedRoles={["ADMIN"]}>
                  <AdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/welcome"
              element={
                <ProtectedRoute allowedRoles={["ADMIN"]}>
                  <RoleWelcomePage />
                </ProtectedRoute>
              }
            />
          </Routes>
          <Suspense fallback={null}><HealthChatbot /></Suspense>
          </div>
        </NotificationProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
