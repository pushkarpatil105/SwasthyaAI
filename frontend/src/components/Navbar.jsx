import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRight, LogOut, Menu, X } from "lucide-react";
import { getHomeRouteForRole, useAuth } from "../context/AuthContext";
import { useNotifications } from "../context/NotificationContext";
import NotificationBell from "./NotificationBell";

function navigation(user) {
  if (!user) return [
    ["Home", "/"], ["Find a doctor", "/patient/doctors"], ["Symptom checker", "/patient/screening"],
    ["For doctors", "/register/doctor"],
  ];
  if (user.role === "PATIENT") return [
    ["Overview", "/patient/dashboard"], ["Find a doctor", "/patient/doctors"],
    ["Symptom checker", "/patient/screening"], ["Visits", "/patient/consultations"],
    ["My health", "/patient/health"], ["Records", "/patient/health-records"], ["Profile", "/patient/profile"],
  ];
  if (user.role === "DOCTOR") return [
    ["Overview", "/doctor/dashboard"],
    ...(user.is_verified ? [["Availability", "/doctor/availability"], ["Consultations", "/doctor/consultations"]] : []),
    ["Profile", "/doctor/profile"],
  ];
  return [["Administration", "/admin/dashboard"]];
}

export function Brand() {
  return <Link to="/" className="brand"><img src="/mark.svg" width="40" height="40" alt=""/>
    <span>Swasthya<span className="text-teal-700">AI</span></span></Link>;
}

export default function Navbar() {
  const { user, logout } = useAuth();
  const { incomingCall, clearIncomingCall, declineCall, rejectingId, rejectError, declinedCall, clearDeclinedCall } = useNotifications();
  const rejecting = incomingCall && rejectingId === incomingCall.session_id;
  const stale = rejectError?.stale && rejectError.sessionId === incomingCall?.session_id;
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [location]);
  async function handleLogout() {
    try { await logout(); } finally { navigate("/login"); }
  }

  return (
    <header className="site-header" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
      <div className="wrap bar">
        <Brand />
        <nav id="navigation" className={open ? "menu expanded" : "menu"} aria-label="Main">
          {navigation(user).map(([title, path]) => <NavLink key={path} to={path}>{title}</NavLink>)}
          {user && <button className="lg:hidden text-left" onClick={handleLogout}>Sign out</button>}
        </nav>
        <div className="flex items-center gap-3 sm:gap-6">
          {user ? <>
            <NotificationBell />
            <Link className="avatar" aria-label="Dashboard" to={getHomeRouteForRole(user.role)}>
              {(user.first_name || user.username || user.role)[0].toUpperCase()}
            </Link>
            <button className="hidden lg:block" title="Sign out" aria-label="Sign out" onClick={handleLogout}><LogOut size={19}/></button>
          </> : <>
            <Link className="font-semibold hover:text-teal-700" to="/login">Sign in</Link>
            <Link className="btn hidden sm:inline-flex" to="/register/patient">Get started <ArrowUpRight size={18}/></Link>
          </>}
          <button aria-label="Toggle navigation" className="lg:hidden" aria-controls="navigation" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? <X/> : <Menu/>}
          </button>
        </div>
      </div>
      {user && incomingCall && <div className="bg-teal-50 p-3 flex flex-wrap justify-center items-center gap-4">
        {stale ? <button onClick={() => clearIncomingCall(incomingCall.session_id)}>Close</button> : <>
          <strong>Incoming video call from {incomingCall.caller_name}</strong>
          {!rejecting && <Link to={`/consultations/${incomingCall.consultation_id}/call`} className="btn">Join call</Link>}
          <button className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-60"
            disabled={rejecting} onClick={() => declineCall(incomingCall.consultation_id, incomingCall.session_id)}>
            {rejecting ? "Declining…" : "Decline"}
          </button>
        </>}
        {rejectError?.sessionId === incomingCall.session_id && <span role="alert" className="text-red-800">{rejectError.message}</span>}
      </div>}
      {user && declinedCall && location.pathname !== `/consultations/${declinedCall.consultation_id}/call` &&
        <div role="status" className="flex justify-center items-center gap-4 bg-amber-50 text-amber-950 p-3">
          <strong>The {declinedCall.sender_role === "DOCTOR" ? "doctor" : "patient"} declined your call.</strong>
          <button aria-label="Dismiss call status" onClick={clearDeclinedCall}><X size={18}/></button>
      </div>}
    </header>
  );
}
