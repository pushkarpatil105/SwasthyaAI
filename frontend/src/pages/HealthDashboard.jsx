import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Bell, Plus, Trash2, FileScan, ArrowUpRight, X } from "lucide-react";
import apiClient from "../api/client";
import { patternName } from "./SymptomChecker";
import { metrics, display, localTime, pressureReview, labReview } from "./healthModules";

const field = "p-2.5 border rounded-lg w-full bg-white text-sm";
const fields = [
  ["systolic", "Systolic · mmHg", 1], ["diastolic", "Diastolic · mmHg", 1],
  ["glucose", "Glucose · mg/dL", .1], ["weight", "Weight · kg", .01], ["height", "Height · cm", .1],
  ["a1c", "Lab HbA1c · %", .01], ["egfr", "Lab eGFR · mL/min/1.73 m²", .01],
];
const endpoints = { readings:"/screening/readings/", reminders:"/screening/reminders/", visits:"/consultations/",
  checks:"/screening/checks/", dengue:"/screening/dengue/history/" };
const stamp = value => new Date(value).toLocaleDateString(undefined,{day:"numeric",month:"short",year:"numeric"});

function Trend({metric, rows}) {
  const key = metric.keys[0];
  const list = rows.filter(r => r[key] != null);
  const latest = list[0];
  const recent = list.slice(0,12).reverse();
  const values = recent.flatMap(r => metric.keys.map(k => Number(r[k])));
  const low = Math.min(...values);
  const range = Math.max(...values) - low;
  const x = i => recent.length === 1 ? 150 : 6 + i * 288 / (recent.length - 1);
  const y = n => range ? 62 - (Number(n)-low) * 54 / range : 35;
  const note = latest && (key === "systolic" ? pressureReview(list) : labReview(key, latest));

  return <section className="panel min-w-0">
    <div className="flex items-center justify-between">
      <h3 className="font-semibold text-slate-700">{metric.name}</h3>
      {metric.guide && <a href={metric.guide} className="text-teal-700 text-xs flex gap-1 items-center" rel="noreferrer" target="_blank">Guide<ArrowUpRight size={14}/></a>}
    </div>
    <p className="mt-2 text-sm text-slate-600"><strong className="text-3xl text-slate-900 tracking-tight tabular-nums">{latest ? display(metric, latest) : "—"}</strong> {metric.unit}</p>
    {latest ? <>
      <svg className="w-full mt-4" viewBox="0 0 300 70" aria-label={metric.name + " last " + recent.length + " readings"} role="img">
        {[8,35,62].map(t => <path key={t} d={"M0 "+ t +"H300"} stroke="#e6edf6" strokeDasharray="4 4"/>)}
        {metric.keys.map((k,j) => <g key={k} stroke={metric.colors[j]}>
          <polyline points={recent.map((r,i) => x(i)+","+y(r[k])).join(" ")} fill="none" strokeWidth="2.6" strokeLinejoin="round"/>
          {recent.map((r,i) => <circle key={r.id} cx={x(i)} cy={y(r[k])} r="3.6" fill="white" strokeWidth="2">
            <title>{new Date(r.measured_at).toLocaleString()} · {k} {Number(r[k])}</title>
          </circle>)}
        </g>)}
      </svg>
      <div className="text-xs text-slate-500 flex justify-between gap-2 mt-2">
        <span>{recent.length === 1 ? "First reading" : stamp(recent[0].measured_at)}</span>
        <span>{stamp(latest.measured_at)}</span>
      </div>
      {key === "systolic" && <p className="text-xs mt-2"><span className="text-blue-700">● Systolic</span>　<span className="text-emerald-700">● Diastolic</span></p>}
      {note && <p role="status" className="mt-3 text-sm p-3 rounded-xl bg-amber-50 text-amber-950">{note}</p>}
    </> : <p className="mt-5 text-sm text-slate-500">{key === "bmi" ? "Log height and weight together." : "No readings yet"}</p>}
  </section>;
}

function ReadingForm({close, add, busy}) {
  return <form className="panel mt-5" onSubmit={e => {
    e.preventDefault();
    const payload = Object.fromEntries([...new FormData(e.currentTarget)].filter(([,v]) => v));
    payload.measured_at = new Date(payload.measured_at).toISOString();
    add(payload);
  }}>
    <div className="flex items-center justify-between"><h2>Log a reading</h2>
      <button type="button" onClick={close} aria-label="Close form"><X size={20}/></button>
    </div>
    <p className="text-slate-600 text-sm mt-1">Fill only what you measured. Check lab units and numbers against the original report.</p>
    <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 my-5">
      <label className="text-sm font-medium">Measured at<input className={field} type="datetime-local" name="measured_at" defaultValue={localTime()} required/></label>
      {fields.map(([key, title, step]) => <label key={key} className="text-sm font-medium">{title}
        <input className={field} name={key} type="number" min={step} step={step} placeholder="Optional"/>
      </label>)}
    </div>
    <button className="btn" disabled={busy}>Save reading</button>
  </form>;
}

export default function HealthDashboard() {
  const [data, setData] = useState({});
  const [failed, setFailed] = useState([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const today = localTime().slice(0,10);

  useEffect(() => {
    const controller = new AbortController();
    for (const [key, url] of Object.entries(endpoints)) {
      apiClient.get(url, {signal:controller.signal}).then(({data}) => {
        if (!controller.signal.aborted) setData(prev => ({...prev, [key]:data}));
      }).catch(() => { if (!controller.signal.aborted) setFailed(prev => [...prev,key]); });
    }
    return () => controller.abort();
  }, []);

  async function change(key, payload, id) {
    if (busy) return;
    if (!payload && !window.confirm("Delete this entry permanently?")) return;
    setError("");
    setBusy(true);
    try {
      const url = endpoints[key] + (id ? id + "/" : "");
      const result = !payload ? await apiClient.delete(url) : id ? await apiClient.patch(url,payload) : await apiClient.post(url,payload);
      setData(prev => {
        const rows = (prev[key] || []).filter(r => r.id !== id);
        if (payload) rows.unshift(result.data);
        rows.sort(key === "readings" ? (a,b) => Date.parse(b.measured_at)-Date.parse(a.measured_at) :
          (a,b) => Number(a.done)-Number(b.done) || a.due.localeCompare(b.due));
        return {...prev, [key]:rows};
      });
      if (key === "readings" && payload) setOpen(false);
      return true;
    } catch (err) {
      const body = err.response?.data;
      setError(body?.non_field_errors?.[0] || body?.detail || "Unable to update. Check the fields and units and try again.");
    } finally { setBusy(false); }
  }
  const screenings = [...(data.checks || []).map(r => ({...r,title:patternName(r),path:"/patient/screening"})),
    ...(data.dengue || []).map(r => ({...r,title:"Dengue · "+r.prediction_label,path:"/patient/screening/dengue"}))]
    .sort((a,b) => Date.parse(b.created_at)-Date.parse(a.created_at));
  const visits = (data.visits || []).slice().sort((a,b) => Date.parse(b.slot_start_time)-Date.parse(a.slot_start_time));

  return <main className="wrap py-10">
    <header className="flex flex-wrap gap-4 items-center justify-between">
      <div><h1 className="font-bold flex gap-3 items-center"><Activity className="text-teal-700"/> My health</h1>
        <p className="mt-1 text-slate-600">Your latest values and up to 12 readings in order.</p></div>
      <div className="flex gap-3 flex-wrap">
        <Link to="/patient/reports" className="btn outline-btn"><FileScan size={18}/>Analyse report</Link>
        <button className="btn" onClick={() => {setOpen(!open); setError("");}}><Plus size={18}/>Log a reading</button>
      </div>
    </header>
    {failed.length > 0 && <p className="mt-4 text-red-700" role="alert">Could not load {failed.join(", ")}. Reload this page to retry.</p>}
    {open && <ReadingForm add={payload => change("readings", payload)} close={() => setOpen(false)} busy={busy}/>}
    {error && <p role="alert" className="sticky top-2 z-10 my-4 p-4 rounded-xl bg-red-50 text-red-800">{error}</p>}
    <p className="mt-5 text-sm text-slate-600">Screening notes are for nonpregnant adults. Home glucose readings cannot diagnose diabetes. Anaemia can affect HbA1c interpretation. Review changes with your clinician.</p>
    {data.readings ? <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5 mt-5">
      {metrics.map(metric => <Trend key={metric.name} metric={metric} rows={data.readings}/>)}
    </div> : !failed.includes("readings") && <p className="mt-6">Loading readings…</p>}
    {!!data.readings?.length && <details className="panel mt-5">
      <summary className="font-semibold cursor-pointer">Reading history ({data.readings.length})</summary>
      <div className="max-h-72 overflow-y-auto mt-3">
        {data.readings.map(row => <div className="flex items-center gap-3 border-t py-3 text-sm" key={row.id}>
          <div className="grow"><p className="font-semibold">{new Date(row.measured_at).toLocaleString()}</p>
            <div className="flex flex-wrap gap-x-4 text-slate-600">
              {metrics.filter(m => row[m.keys[0]] != null).map(m => <span key={m.name}>{m.name} {display(m,row)} {m.unit}</span>)}
              {row.height && <span>Height {Number(row.height)} cm</span>}
            </div>
          </div>
          <button className="text-red-700 p-2" disabled={busy} aria-label="Delete reading" onClick={() => change("readings", null, row.id)}><Trash2 size={17}/></button>
        </div>)}
      </div>
    </details>}
    <div className="grid lg:grid-cols-3 gap-5 mt-5 items-start">
      <section className="panel">
        <h2 className="flex gap-2 items-center"><Bell size={19}/> Follow-ups</h2>
        <p className="text-slate-600 mt-2 text-sm">Private reminders appear here when you visit.</p>
        <form className="space-y-2 my-4" onSubmit={async e => {
          e.preventDefault();
          const form = e.currentTarget;
          if (await change("reminders", Object.fromEntries(new FormData(form)))) form.reset();
        }}>
          <input required aria-label="Follow-up title" name="title" maxLength={120} className={field} placeholder="Review results with doctor"/>
          <div className="flex gap-2"><input required aria-label="Due date" type="date" name="due" defaultValue={today} className={field}/>
            <button className="btn" disabled={busy || !data.reminders}>Add</button></div>
        </form>
        {data.reminders?.map(row => <div key={row.id} className="flex gap-3 items-center border-t py-3 text-sm">
          <label className="flex gap-3 items-center grow min-w-0">
            <input type="checkbox" disabled={busy} checked={row.done} onChange={() => change("reminders", {done:!row.done},row.id)}/>
            <span className={"break-words min-w-0 " + (row.done ? "line-through text-slate-500" : "font-medium")}>{row.title}
              <span className={"block text-xs " + (!row.done && row.due <= today ? "text-orange-700" : "text-slate-500")}>
                {!row.done && row.due <= today && (row.due === today ? "Today · " : "Overdue · ")}{row.due}
              </span>
            </span>
          </label>
          <button aria-label="Delete reminder" disabled={busy} onClick={() => change("reminders",null,row.id)}><Trash2 size={16}/></button>
        </div>)}
      </section>
      <section className="panel">
        <h2>Saved screenings</h2>
        <p className="text-slate-600 text-sm my-2">Experimental results cannot diagnose illness.</p>
        {screenings.slice(0,5).map(row => <Link to={row.path} key={row.path+row.id} className="block py-3 border-t text-sm">
          <p className="font-semibold">{row.title}</p>{stamp(row.created_at)}</Link>)}
        <Link to="/patient/screening" className="text-sm font-bold text-teal-700">Check symptoms →</Link>
      </section>
      <section className="panel">
        <h2 className="mb-3">Consultations</h2>
        {visits.slice(0,5).map(row => <div key={row.id} className="py-3 border-t text-sm">
          <p className="font-semibold">{row.doctor_name}</p>{stamp(row.slot_start_time)} · {row.status.toLowerCase()}
        </div>)}
        <Link to="/patient/consultations" className="text-sm font-bold text-teal-700">View visits →</Link>
      </section>
    </div>
  </main>;
}
