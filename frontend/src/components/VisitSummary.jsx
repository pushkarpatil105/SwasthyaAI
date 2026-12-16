import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarDays, Video } from "lucide-react";
import { useNotifications } from "../context/NotificationContext";
import apiClient from "../api/client";

export default function VisitSummary({ doctor = false }) {
  const { consultationRefreshTick } = useNotifications();
  const [visits, setVisits] = useState([]);
  const [status, setStatus] = useState("Loading visits…");
  const path = doctor ? "/doctor/consultations" : "/patient/consultations";
  useEffect(() => {
    let active = true;
    apiClient.get("/consultations/").then(({ data }) => {
      if (active) {
        setVisits(data.filter(v => ["PENDING", "ACCEPTED"].includes(v.status) && Date.parse(v.slot_end_time) > Date.now())
          .sort((a,b) => Date.parse(a.slot_start_time) - Date.parse(b.slot_start_time)));
        setStatus("");
      }
    }).catch(() => { if (active) setStatus("Could not load visits. Open consultations to retry."); });
    return () => { active = false; };
  }, [consultationRefreshTick]);

  return <section className="panel">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2>Upcoming visits</h2>
      <Link className="text-teal-700 text-sm font-bold" to={path}>All consultations →</Link>
    </div>
    {status ? <p className="mt-4 text-slate-600">{status}</p> : visits.length === 0 ?
      <div className="mt-5 flex gap-4 items-center bg-slate-50 rounded-xl p-5">
        <CalendarDays className="text-teal-600 shrink-0"/>
        <div><p className="font-semibold">No upcoming visits</p>
          <Link to={doctor ? "/doctor/availability" : "/patient/doctors"} className="text-sm text-teal-700">
            {doctor ? "Set your availability" : "Find a doctor to book a visit"} →
          </Link>
        </div>
      </div> :
      visits.slice(0,3).map(v => <div key={v.id} className="mt-4 border-t pt-4 flex flex-wrap gap-4 items-center justify-between">
        <div><h3 className="font-bold">{doctor ? v.patient_name : v.doctor_name}</h3>
          <p className="text-sm text-slate-600">{new Date(v.slot_start_time).toLocaleString(undefined, {dateStyle:"medium",timeStyle:"short"})}</p>
        </div>
        {v.status === "PENDING" ? <Link to={path} className="font-semibold text-sm text-amber-800">{doctor ? "Review request →" : "Awaiting approval"}</Link> :
          <Link className="btn text-sm" to={`/consultations/${v.id}/call`}><Video size={17}/> Video visit</Link>}
      </div>)}
  </section>;
}
