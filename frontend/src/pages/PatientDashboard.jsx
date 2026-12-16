import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, UserRound, Activity, FileScan, ArrowUpRight } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import apiClient from "../api/client";
import VisitSummary from "../components/VisitSummary";
import { CareLinks } from "./LandingPage";
import { localTime } from "./healthModules";

export default function PatientDashboard() {
  const { user } = useAuth();
  const [profile, setProfile] = useState();
  const [records, setRecords] = useState([]);
  const [due, setDue] = useState(0);
  const [status, setStatus] = useState("Loading records…");

  useEffect(() => {
    let active = true;
    apiClient.get("/screening/reminders/").then(({data}) => {
      const today = localTime().slice(0,10);
      if (active) setDue(data.filter(row => !row.done && row.due <= today).length);
    }).catch(() => { if (active) setDue(null); });
    apiClient.get("/profiles/patient/").then(({data}) => {
      if (active) setProfile(data.profile);
    }).catch(() => { if (active) setProfile(undefined); });
    apiClient.get("/health-records/").then(({data}) => {
      if (!active) return;
      setRecords(data.slice(0, 3));
      setStatus(data.length ? "" : "Your saved reports and prescriptions will appear here.");
    }).catch(() => { if (active) setStatus("Could not load records."); });
    return () => { active = false; };
  }, []);

  return <main className="wrap py-10">
    <div className="flex flex-wrap gap-4 items-center justify-between">
      <div>
        <p className="text-sm text-teal-700 font-semibold mb-1">{new Date().toLocaleDateString(undefined, { weekday:"long", month:"long", day:"numeric" })}</p>
        <h1 className="font-bold">Welcome, {profile?.full_name || user.first_name || user.username}</h1>
      </div>
      <Link to="/patient/profile" className="btn outline-btn"><UserRound size={18}/>{profile === null ? "Complete profile" : "My profile"}</Link>
    </div>
    <CareLinks/>
    <div className="grid md:grid-cols-2 gap-5 mt-5">
      {[[Activity, "My health", due === null ? "Follow-ups unavailable · Open my health" : due ? due + (due === 1 ? " follow-up due" : " follow-ups due") : "Track readings, trends and follow-ups", "health"],
        [FileScan, "Report analyser", "Review a lab report or share it with your doctor", "reports"]].map(([Icon, title, text, route]) =>
        <Link key={route} to={"/patient/" + route} className="flex gap-4 items-center rounded-2xl border bg-white p-5 hover:border-teal-400">
          <Icon size={25} className="shrink-0 text-teal-700"/>
          <div className="grow"><h2 className="font-bold text-lg">{title}</h2><p className="text-sm text-slate-600">{text}</p></div>
          <ArrowUpRight className="text-teal-700 shrink-0" size={18}/>
        </Link>)}
    </div>
    <div className="grid lg:grid-cols-[3fr_2fr] gap-5 mt-6">
      <VisitSummary/>
      <section className="panel">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2>Recent records</h2><Link to="/patient/health-records" className="text-sm text-teal-700 font-bold">View all →</Link>
        </div>
        {status && <p className="mt-4 text-slate-600">{status}</p>}
        {records.map(item => <Link key={item.id} to="/patient/health-records" state={{recordId:item.id}} className="flex gap-3 items-center border-t mt-4 pt-4 hover:text-teal-700">
          <FileText size={20} className="text-teal-700 shrink-0"/>
          <div className="min-w-0"><p className="truncate font-semibold">{item.title}</p>
            <p className="text-slate-600 text-sm">{item.record_date}</p></div>
        </Link>)}
      </section>
    </div>
  </main>;
}
