import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { FileScan, UploadCloud, ShieldCheck, FileText, LoaderCircle } from "lucide-react";
import apiClient from "../api/client";

const input = "w-full rounded-lg border p-3 text-sm bg-white mt-2";
const guides = {
  "Blood count": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
  "Blood sugar": "https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis",
  "Kidney function": "https://www.niddk.nih.gov/health-information/kidney-disease/chronic-kidney-disease-ckd/tests-diagnosis",
};

function Results({ data }) {
  const outside = data.rows.filter(row => ["Below", "Above"].includes(row.flag)).length;
  return <section className="panel space-y-4 min-w-0" aria-live="polite">
    <h2>{data.rows.length ? "Check your extracted results" : "No supported rows found"}</h2>
    <p className="text-sm text-slate-600">{data.pages} page(s) · {data.rows.length} readings · {outside} outside the printed range</p>
    <p className="bg-amber-50 text-amber-950 text-sm p-4 rounded-xl">Some rows may be missed or misread. Check every number, decimal, unit and range against the original. A result within range does not rule out illness. Review the full report with your clinician.</p>
    {!data.rows.length && <p>Try a clearer image or a text PDF with the test, number, unit and range on one line.</p>}
    {Object.entries(guides).map(([section, url]) => {
      const rows = data.rows.filter(row => row.module === section);
      if (!rows.length) return null;
      return <div key={section}>
        <a className="font-bold text-teal-700 hover:underline" target="_blank" rel="noreferrer" href={url}>{section} ↗</a>
        {rows.map((row, i) => <article key={i} className="mt-3 border rounded-xl p-4 text-sm">
          <div className="flex flex-wrap gap-2 justify-between items-center">
            <h3 className="font-bold text-base">{row.name}</h3>
            <span className={"px-3 py-1 rounded-full text-xs font-semibold " + (["Below","Above"].includes(row.flag) ? "bg-orange-100 text-orange-900" : "bg-slate-100 text-slate-700")}>{row.flag}{row.reference ? " range" : ""}</span>
          </div>
          <p className="my-2"><strong className="text-xl tabular-nums">{row.value}</strong> {row.unit}
            {row.reference && <span className="ml-3 text-slate-600">Reference {row.reference}</span>}</p>
          <p>{row.description}</p>
          <p className="mt-3 text-xs text-slate-500 break-words">Page {row.page} · {row.method} · {row.line}</p>
        </article>)}
      </div>;
    })}
    <div className="flex flex-wrap gap-3">
      <Link to="/patient/doctors" className="btn">Find a doctor</Link>
      <Link to="/patient/health" className="btn outline-btn">Log verified readings</Link>
    </div>
  </section>;
}

function ShareReport({ attachment }) {
  const [visits, setVisits] = useState([]);
  const [shares, setShares] = useState([]);
  const [visit, setVisit] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get("/consultations/"), apiClient.get("/screening/shares/")]).then(([v,s]) => {
      if (!active) return;
      setVisits(v.data.filter(c => c.status === "ACCEPTED"));
      setShares(s.data.filter(row => row.attachment === attachment.id));
    }).catch(() => { if (active) setError("Unable to check sharing. Reload to try again."); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, [attachment.id]);

  async function change(share) {
    setBusy(true);
    setError("");
    try {
      if (share) {
        await apiClient.delete("/screening/shares/" + share.id + "/");
        setShares(shares.filter(s => s.id !== share.id));
      } else {
        const {data} = await apiClient.post("/screening/shares/", {visit, attachment:attachment.id});
        setShares([...shares, {id:data.id, visit, doctor:visits.find(v => v.id === visit).doctor_name}]);
        setVisit("");
      }
    } catch { setError("Sharing could not be updated. Refresh and check the visit status."); }
    finally { setBusy(false); }
  }

  return <section className="panel text-sm space-y-3">
    <h2 className="flex items-center gap-2"><ShieldCheck size={21}/> Visit access</h2>
    <p className="break-words">Share the original <strong>{attachment.original_filename}</strong> with one verified doctor while the visit is accepted. Revoking stops new downloads. Already downloaded copies remain.</p>
    {shares.map(s => <div className="flex items-center gap-2 justify-between p-3 rounded-xl bg-teal-50" key={s.id}>
      <div>Shared with {s.doctor}<br/>{visits.find(v => v.id === s.visit) && new Date(visits.find(v => v.id === s.visit).slot_start_time).toLocaleString()}</div>
      <button disabled={busy} onClick={() => change(s)} className="text-red-700 font-bold">Revoke</button>
    </div>)}
    {visits.length > shares.length ? <>
      <select aria-label="Accepted visit" value={visit} onChange={e => setVisit(e.target.value)} disabled={busy} className={input}>
        <option value="">Choose an accepted visit</option>
        {visits.filter(v => !shares.some(s => s.visit === v.id)).map(v =>
          <option key={v.id} value={v.id}>{v.doctor_name} · {new Date(v.slot_start_time).toLocaleString()}</option>)}
      </select>
      <button type="button" className="btn outline-btn" disabled={!visit || busy} onClick={() => change()}>Share original file</button>
    </> : !busy && !visits.length && !error && <Link className="block text-teal-700 font-semibold" to="/patient/doctors">Book a visit to share a report →</Link>}
    {error && <p role="alert" className="text-red-700">{error}</p>}
  </section>;
}

export default function ReportAnalyser() {
  const initial = useLocation().state?.attachment;
  const [source, setSource] = useState(initial || "");
  const [file, setFile] = useState(null);
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState("Loading records…");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);
  const attachment = files.find(item => item.id === source);
  useEffect(() => {
    let active = true;
    apiClient.get("/health-records/").then(({data}) => {
      if (!active) return;
      const files = data.flatMap(record => record.attachments.map(att => ({...att, title:record.title})));
      setFiles(files);
      setLoading(files.length ? "" : "No saved attachments yet.");
      if (initial && !files.some(item => item.id === initial)) setSource("");
    }).catch(() => { if (active) setLoading("Could not load records."); });
    return () => { active = false; };
  }, [initial]);

  async function analyse() {
    setBusy(true);
    setError("");
    setData(null);
    try {
      const body = new FormData();
      if (attachment) body.append("attachment", attachment.id);
      else body.append("file", file);
      const response = await apiClient.post("/screening/analyse/", body, {headers:{"Content-Type":"multipart/form-data"}});
      setData(response.data);
    } catch (err) { setError(err.response?.data?.detail || "Could not read the file. Try a smaller or clearer report."); }
    finally { setBusy(false); }
  }
  return <main className="wrap py-10">
    <h1 className="font-bold flex gap-3 items-center"><FileScan className="text-teal-700"/> Report analyser</h1>
    <p className="mt-2 text-slate-600">Review printed lab values with AI-assisted text recognition. This tool cannot make a diagnosis.</p>
    <div className="mt-6 grid lg:grid-cols-[2fr_3fr] gap-5 items-start">
      <div className="space-y-5 min-w-0">
        <fieldset disabled={busy} className="panel min-w-0 space-y-4">
          <h2>Choose a report</h2>
          <select value={source} aria-label="Report source" className={input} onChange={e => {setSource(e.target.value); setFile(null); setData(null); setError("");}}>
            <option value="">New file · analyse once</option>
            {files.map(att => <option key={att.id} value={att.id}>{att.title} · {att.original_filename}</option>)}
          </select>
          {loading && <p className="text-xs text-slate-500">{loading}</p>}
          {!source && <label className="block border-2 border-dashed border-blue-200 bg-blue-50/50 p-5 text-center rounded-xl text-sm">
            <UploadCloud size={30} className="mx-auto text-teal-700 mb-3"/>PDF up to 5 pages, JPG or PNG · 10 MB
            <input type="file" className="mt-3 block w-full text-xs file:bg-white file:border file:border-blue-200 file:p-2 file:rounded-lg file:text-teal-700 file:mr-2"
              accept=".jpg,.jpeg,.png,.pdf" onChange={e => {setFile(e.target.files[0]); setData(null); setError("");}}/>
          </label>}
          <p className="text-sm text-slate-600">Processing runs on this app’s server. One-time files and extracted values aren’t added to your records.</p>
          <button className="btn w-full" disabled={busy || !(attachment || file)} onClick={analyse}>
            {busy ? <><LoaderCircle size={20} className="animate-spin"/>Reading report…</> : "Analyse report"}
          </button>
          {error && <p role="alert" className="text-red-700">{error}</p>}
          <Link className="block text-sm text-teal-700 font-semibold" to="/patient/health-records">Save or manage files in Records →</Link>
        </fieldset>
        {attachment && <ShareReport key={attachment.id} attachment={attachment}/>}
      </div>
      {data ? <Results data={data}/> : <section className="panel space-y-4">
        <FileText size={32} className="text-teal-700"/>
        <h2>What the reader can check</h2>
        <p>Use a clear English report with one test per line. The reader compares numbers only with two-sided ranges printed beside them.</p>
        {Object.entries(guides).map(([key, url], i) => <div key={key} className="border-t pt-4">
          <a className="font-bold text-teal-700" href={url} target="_blank" rel="noreferrer">{key} ↗</a>
          <p className="mt-1 text-sm text-slate-600">{["Haemoglobin, white and red blood cells, haematocrit, platelets", "Glucose, fasting glucose and HbA1c", "Creatinine and eGFR"][i]}</p>
        </div>)}
        <a className="inline-block text-teal-700 text-sm underline" href="https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/" target="_blank" rel="noreferrer">How to understand lab results · MedlinePlus</a>
      </section>}
    </div>
  </main>;
}
