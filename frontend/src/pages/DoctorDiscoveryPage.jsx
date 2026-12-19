import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { ArrowRight, BadgeCheck, CalendarDays, RefreshCw, Search } from "lucide-react";
import apiClient from "../api/client";
import PatientsSeen from "../components/PatientsSeen";

function nextTime(doc) {
  return Date.parse(doc.upcoming_slots[0]?.start_time) || Infinity;
}

export default function DoctorDiscoveryPage() {
  const [doctors, setDoctors] = useState([]);
  const [query, setQuery] = useState(useLocation().state?.specialty || "");
  const [online, setOnline] = useState(false);
  const [slots, setSlots] = useState(false);
  const [tick, setTick] = useState(0);
  const [status, setStatus] = useState("Loading doctors…");

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function refresh() {
      try {
        const { data } = await apiClient.get("/consultations/doctors/", { signal:controller.signal });
        if (controller.signal.aborted) return;
        setDoctors(data.sort((a,b) => nextTime(a) - nextTime(b) || a.full_name.localeCompare(b.full_name)));
        setStatus("");
      } catch {
        if (!controller.signal.aborted) setStatus("Unable to update availability. Please refresh.");
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(refresh, 30000);
      }
    }
    refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [tick]);

  const results = doctors.filter(doc =>
    (!online || doc.recently_online) && (!slots || doc.upcoming_slots.length) &&
    [doc.full_name, doc.specialization, doc.qualification].join(" ").toLowerCase().includes(query.trim().toLowerCase())
  );
  return <main className="wrap py-10">
    <div className="flex flex-wrap gap-4 items-center justify-between mb-6">
      <div><h1 className="font-bold">Find a doctor</h1>
        <p className="mt-1 text-slate-600">Choose a time with a verified doctor. Online activity doesn’t guarantee an immediate visit.</p>
      </div>
      <Link to="/patient/consultations" className="btn outline-btn text-sm"><CalendarDays size={18}/> My visits</Link>
    </div>
    <section className="flex flex-wrap gap-5 items-center rounded-2xl border bg-white p-4 mb-6">
      <div className="relative flex-1 min-w-[min(100%,290px)]">
        <Search className="absolute top-3 left-3 text-slate-500" size={19}/>
        <input type="search" value={query} onChange={e => setQuery(e.target.value)}
          placeholder="Search by doctor or specialty" aria-label="Search by doctor or specialty"
          className="pl-10 pr-3 py-3 bg-slate-50 rounded-xl w-full text-sm border"/>
      </div>
      <label className="flex gap-2 text-sm items-center"><input type="checkbox" checked={online} onChange={e => setOnline(e.target.checked)}/> Recently online</label>
      <label className="flex gap-2 text-sm items-center"><input type="checkbox" checked={slots} onChange={e => setSlots(e.target.checked)}/> Open slots</label>
      <button onClick={() => setTick(tick + 1)} className="text-teal-700 p-2" aria-label="Refresh availability"><RefreshCw size={18}/></button>
    </section>
    {status ? <p role="status" className="panel">{status}</p> : results.length === 0 ?
      <section className="panel text-center">
        <h2>{doctors.length ? "No matches" : "No verified doctors listed yet"}</h2>
        {doctors.length ? <button className="text-teal-700 mt-3" onClick={() => { setQuery(""); setOnline(false); setSlots(false); }}>Clear filters</button> :
          <p className="mt-2 text-slate-600">Check back later for new listings.</p>}
      </section> :
      <div className="grid gap-5 md:grid-cols-2">
        {results.map(doc => <Link to={"/patient/doctors/" + doc.id} key={doc.id} className="panel flex flex-col hover:border-teal-400">
          <div className="flex gap-4">
            <div className="avatar shrink-0 !w-14 !h-14">{doc.full_name.replace(/^Dr\.?\s+/i,"").split(/\s+/).slice(0,2).map(p => p[0]).join("").toUpperCase()}</div>
            <div>
              <h2>{doc.full_name} <BadgeCheck className="inline text-teal-700" size={19} aria-label="Verified"/></h2>
              <p className="font-semibold text-teal-800">{doc.specialization}</p>
              <p className="text-sm text-slate-600">{doc.qualification} · {doc.years_of_experience} years of experience</p>
              <div className="mt-1.5"><PatientsSeen count={doc.patients_seen} visits={doc.completed_visits} /></div>
              {doc.recently_online && <p className="mt-2 text-xs font-semibold text-emerald-700">● Recently online</p>}
            </div>
          </div>
          <p className="text-slate-600 text-sm my-4 line-clamp-2">{doc.professional_bio}</p>
          <div className="mt-auto border-t pt-4 flex gap-3 justify-between items-center flex-wrap text-sm font-medium">
            <span>{doc.upcoming_slots.length ? "Next opening · " + new Date(nextTime(doc)).toLocaleString(undefined, {dateStyle:"medium", timeStyle:"short"}) : "No open slots"}</span>
            <span className="inline-flex items-center gap-2 font-bold text-teal-700">View profile <ArrowRight size={16}/></span>
          </div>
        </Link>)}
      </div>}
  </main>;
}
