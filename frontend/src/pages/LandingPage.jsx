import { Link, Navigate } from "react-router-dom";
import { ArrowRight, ArrowUpRight, BadgeCheck, CalendarDays, FolderHeart, LockKeyhole, Plus, ScanLine, ShieldCheck, Sparkles, Stethoscope, Video } from "lucide-react";
import { Brand } from "../components/Navbar";
import { getHomeRouteForRole, useAuth } from "../context/AuthContext";

export function CareLinks() {
  const services = [
    [Stethoscope, "Find a doctor", "Explore verified doctors by specialty and availability.", "doctors", "sky"],
    [ScanLine, "Symptom checker", "Explore overlapping symptoms and next steps.", "screening", "violet"],
    [CalendarDays, "Consultations", "Manage appointments and join your video visits.", "consultations", "mint"],
    [FolderHeart, "Health records", "Keep reports and prescriptions together in one private space.", "health-records", "peach"],
  ];
  return <div className="care-links">
    {services.map(([Icon, title, text, path, color]) => (
      <Link className={"care-link " + color} key={path} to={"/patient/" + path}>
        <div className="flex items-center justify-between"><span className="tile"><Icon size={27}/></span><ArrowUpRight size={21}/></div>
        <h3>{title}</h3><p>{text}</p>
      </Link>
    ))}
  </div>;
}

export default function LandingPage() {
  const { user } = useAuth();
  if (user) return <Navigate replace to={getHomeRouteForRole(user.role)} />;
  return (
    <main className="landing">
      <section className="hero">
        <div className="wrap hero-layout">
          <div className="hero-copy">
            <div className="eyebrow"><Sparkles size={16}/> AI-assisted healthcare</div>
            <h1>Healthcare that<br/><span>comes to you.</span></h1>
            <p>Meet verified doctors over video, check your symptoms, and manage your health records in one place.</p>
            <div className="actions">
              <Link className="btn" to="/patient/doctors"><Video size={21}/> Find a doctor</Link>
              <Link className="btn outline-btn" to="/patient/screening"><ScanLine size={21}/> Check symptoms</Link>
            </div>
            <div className="trust"><span><ShieldCheck/> Verified doctors</span><span><LockKeyhole/> Private records</span></div>
          </div>
          <div className="portrait" aria-hidden="true">
            <div className="disc"/>
            <Plus className="plus p-one"/><Plus className="plus p-two"/><Plus className="plus p-three"/>
            <svg className="pulse" viewBox="0 0 620 140" fill="none">
              <path d="M0 74H65L78 55L95 90L117 12L140 126L161 74H420L441 48L462 93L484 12L504 121L525 74H620" stroke="white" strokeWidth="3.5" strokeLinejoin="round"/>
            </svg>
            <img src="/physician.png" alt="" fetchPriority="high"/>
            <div className="float-card top-card"><span><Video size={22}/></span><div>Video visits<small>One-on-one care</small></div></div>
            <div className="float-card bottom-card"><span><BadgeCheck size={26}/></span><div>Verified doctors<small>Credentials reviewed</small></div></div>
          </div>
        </div>
      </section>
      <section className="wrap services">
        <h2>How can we help you?</h2>
        <CareLinks/>
      </section>
      <section className="wrap join">
        <div><h2>Are you a doctor?</h2><p>Submit your credentials for review and set your own consultation hours.</p></div>
        <Link className="btn" to="/register/doctor">Join as a doctor <ArrowRight size={18}/></Link>
      </section>
      <footer className="wrap flex flex-wrap justify-between items-center gap-4 py-10 text-sm text-slate-600">
        <Brand/> Experimental screening cannot diagnose illness. For emergencies, seek immediate local care.
      </footer>
    </main>
  );
}
