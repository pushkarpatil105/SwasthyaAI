import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, Check, History, Plus, ScanLine, Video } from "lucide-react";
import apiClient from "../api/client";

const labels = {
  fever: "Fever", headache: "Headache", chills: "Chills", fatigue: "Tiredness",
  muscle_pain: "Muscle aches", joint_pain: "Joint pain", joint_swelling: "Swollen joints",
  eye_pain: "Pain behind eyes", rash: "Rash", nausea: "Nausea",
  cough: "Cough", sore_throat: "Sore throat", runny_nose: "Runny nose",
  wheezing: "Wheezing", diarrhoea: "Diarrhoea", constipation: "Constipation",
  burning: "Burning when urinating", frequency: "Frequent urge to urinate",
};
const questions = {
  gradual_fever: ["Fever came on gradually", ["fever"]],
  prolonged_cough: ["Prolonged cough", ["cough"]],
  night_sweats: ["Night sweats", ["cough"]],
  night_cough: ["Cough worse at night", ["cough"]],
  side_pain: ["Pain in my side or back", ["burning", "frequency"]],
};
const label = key => labels[key] || questions[key]?.[0] || key;
const visible = (key, selected) => questions[key][1].some(item => selected.includes(item));
const sources = {
  Dengue: "https://www.cdc.gov/dengue/signs-symptoms/index.html",
  Chikungunya: "https://www.cdc.gov/chikungunya/signs-symptoms/index.html",
  Malaria: "https://www.who.int/news-room/fact-sheets/detail/malaria",
  Influenza: "https://www.cdc.gov/flu/signs-symptoms/index.html",
  Typhoid: "https://www.cdc.gov/typhoid-fever/hcp/clinical-guidance/index.html",
  Asthma: "https://www.nhlbi.nih.gov/health/asthma/symptoms",
  Tuberculosis: "https://www.who.int/news-room/fact-sheets/detail/tuberculosis",
  "Urinary tract infection": "https://www.niddk.nih.gov/health-information/urologic-diseases/bladder-infection-uti-in-adults/symptoms-causes",
};

export function patternName(item) {
  return item.matches?.map(match => match.name).join(" · ") || item.pattern || "Inconclusive";
}

export default function SymptomChecker() {
  const [chosen, setChosen] = useState([]);
  const [save, setSave] = useState(false);
  const [warning, setWarning] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [historyStatus, setHistoryStatus] = useState("Loading history…");
  const [result, setResult] = useState(null);
  const followUps = Object.keys(questions).filter(key => visible(key, chosen));
  const urinary = chosen.includes("burning") || chosen.includes("frequency");
  const urgent = urinary && ["fever", "chills", "side_pain", "nausea"].some(key => chosen.includes(key));
  const found = name => result?.matches.some(match => match.name === name);
  function chip(key) {
    const selected = chosen.includes(key);
    return <button type="button" key={key} aria-pressed={selected}
      onClick={() => {
        const next = selected ? chosen.filter(k => k !== key) : [...chosen, key];
        setChosen(next.filter(k => !questions[k] || visible(k, next)));
      }}
      className="inline-flex gap-2 items-center px-4 py-2.5 border rounded-full text-sm font-medium aria-pressed:bg-teal-50 aria-pressed:border-teal-600 aria-pressed:text-teal-800 enabled:hover:border-teal-400">
      {selected ? <Check size={16}/> : <Plus size={16}/>}{label(key)}
    </button>;
  }
  useEffect(() => {
    let active = true;
    apiClient.get("/screening/checks/").then(({ data }) => {
      if (active) {
        setHistory(data);
        setHistoryStatus("");
      }
    }).catch(() => { if (active) setHistoryStatus("Could not load previous checks."); });
    return () => { active = false; };
  }, [result]);

  async function compare(e) {
    e.preventDefault();
    if (warning !== "no" || busy || !chosen.length) return;
    setBusy(true);
    setError("");
    try {
      const { data } = await apiClient.post("/screening/checks/", {
        symptoms: chosen, save, warning_signs: false,
      });
      setResult(data);
      window.scrollTo(0, 0);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not compare symptoms. Please try again.");
    } finally { setBusy(false); }
  }

  return <main className="wrap py-10">
    <div className="flex items-center gap-3"><ScanLine className="text-teal-700"/><h1 className="font-bold">Symptom checker</h1></div>
    <p className="mt-2 text-slate-600">Explore fever, respiratory and urinary patterns. Synthetic examples and rules cannot diagnose or rule out disease.</p>
    <div className="mt-6 grid gap-6 lg:grid-cols-[2fr_1fr] items-start">
      <div className="space-y-5">
        <section className="rounded-2xl p-5 border border-amber-200 bg-amber-50 text-amber-950">
          <h2 className="flex gap-2 items-center font-bold"><AlertTriangle size={20}/> Check for warning signs</h2>
          <p className="text-sm mt-2 leading-relaxed">Seek emergency care now for difficulty breathing, confusion, bleeding, belly pain, repeated vomiting, extreme weakness or other severe symptoms. Don’t wait for a result or an online visit.</p>
          <p className="text-sm mt-2">If malaria is possible, get medical assessment and testing immediately.</p>
          {!result && <fieldset className="mt-4" disabled={busy}>
            <legend className="text-sm font-semibold mb-2">Do you have any warning signs?</legend>
            <div className="flex flex-wrap gap-5">{[["yes", "Yes or unsure"], ["no", "No"]].map(([value, label]) =>
              <label className="inline-flex gap-2 items-center text-sm cursor-pointer" key={value}>
                <input type="radio" name="danger" value={value} checked={warning === value} onChange={() => setWarning(value)}/>{label}
              </label>)}</div>
          </fieldset>}
        </section>
        {warning === "yes" ? <p role="alert" className="p-5 font-bold bg-red-50 rounded-xl text-red-800">Seek immediate in-person care. Contact local emergency services now.</p> :
        result ? <section role="status" className="panel space-y-4">
          <p className="font-bold text-teal-700 text-sm">Educational check · {result.id ? "Saved" : "Unsaved"}</p>
          <h2>{result.matches.length > 1 ? "Several patterns overlap" : result.matches.length ? "A pattern to discuss" : "Inconclusive"}</h2>
          <p className="text-sm text-slate-600">{result.matches.length ? "These matches are unranked. Different illnesses can share symptoms." : "There is no clear match. This does not mean low risk."}</p>
          {found("Malaria") && <p className="rounded-xl p-4 bg-amber-50 text-amber-950 font-semibold">Get immediate in-person medical assessment and malaria testing. Don’t wait for an online visit.</p>}
          {urgent && <p className="text-red-800 font-bold">Seek care right away for urinary symptoms with possible signs of a kidney infection.</p>}
          {result.matches.map(match => <div key={match.name} className="rounded-xl border p-4">
            <p className="text-xs text-slate-500">{match.module} check</p>
            <a className="font-bold text-lg text-teal-700 hover:underline" href={sources[match.name]} target="_blank" rel="noreferrer">{match.name} ↗</a>
            <p className="mt-1 text-sm">{match.evidence.map(label).join(" · ")}</p>
          </div>)}
          {found("Dengue") && <p>Ask a clinician about a dengue blood test. A blood count alone cannot confirm dengue.</p>}
          {found("Typhoid") && <p>Seek prompt medical care and ask about a blood culture.</p>}
          {found("Tuberculosis") && <p>Seek prompt in-person evaluation and ask about TB testing.</p>}
          {urinary && <p>Contact a clinician about your urinary symptoms and whether you need a urine test.</p>}
          <p className="text-sm text-slate-600">Selected · {result.symptoms.map(label).join(", ")}</p>
          <p className="font-medium">{result.disclaimer}</p>
          <div className="flex flex-wrap gap-3">
            <Link to="/patient/doctors" state={{specialty:"General Medicine"}} className="btn"><Video size={18}/> Find a general physician</Link>
            <Link to="/patient/reports" className="btn outline-btn">Review lab report</Link>
            <button className="btn outline-btn" onClick={() => { setResult(null); setChosen([]); setWarning(""); setSave(false); }}>Start over</button>
          </div>
        </section> :
        <form onSubmit={compare} className="panel">
          <fieldset disabled={busy || warning !== "no"} className="disabled:opacity-60">
            <legend className="font-bold text-xl">What symptoms do you have?</legend>
            <p className="mt-2 text-sm text-slate-600">Select all that apply. Unselected symptoms count as absent.</p>
            <div className="flex gap-2 flex-wrap my-5">
              {Object.keys(labels).map(chip)}
            </div>
            {!!followUps.length && <div className="bg-slate-50 rounded-xl p-4 mb-5">
              <p className="font-semibold mb-3">Do any of these also apply?</p>
              <div className="flex flex-wrap gap-2">{followUps.map(chip)}</div>
            </div>}
            {urgent && <p role="alert" className="text-red-800 mb-4 font-semibold">Seek care right away. These urinary symptoms may indicate a kidney infection.</p>}
            <label className="flex gap-2 items-center text-sm"><input type="checkbox" checked={save} onChange={e => setSave(e.target.checked)}/>Save my symptoms and result to my private history</label>
            {error && <p role="alert" className="text-red-700 mt-3">{error}</p>}
            <button className="btn mt-6 disabled:cursor-not-allowed" disabled={!chosen.length || busy}>
              {busy ? "Comparing…" : "Compare symptoms"} <ArrowRight size={18}/>
            </button>
          </fieldset>
        </form>}
      </div>
      <aside className="space-y-5">
        <section className="panel text-sm">
          <h2>About the patterns</h2>
          <p className="text-slate-600 mt-2">Read about symptoms and testing from CDC, WHO and NIH.</p>
          <div className="flex gap-x-4 gap-y-2 flex-wrap mt-4">{Object.entries(sources).map(([name, href]) =>
            <a key={name} href={href} target="_blank" rel="noreferrer" className="text-teal-700 underline">{name}</a>)}</div>
          <Link className="block mt-5 pt-4 border-t text-teal-700 font-semibold" to="/patient/screening/dengue">Dengue questionnaire &amp; previous results →</Link>
        </section>
        <section className="panel">
          <h2 className="flex gap-2 items-center"><History size={19}/> Saved checks</h2>
          <p className="text-sm mt-2 text-slate-600">{historyStatus || (!history.length && "No saved checks yet.")}</p>
          <div className="max-h-96 overflow-auto">
            {history.map(item => <details key={item.id} className="mt-3 pt-3 border-t text-sm">
              <summary className="cursor-pointer font-semibold">{patternName(item)} · {new Date(item.created_at).toLocaleDateString()}</summary>
              <p className="mt-2 text-slate-600">{item.symptoms.map(label).join(", ")}</p>
              <small>Experimental · {item.model_identifier}</small>
            </details>)}
          </div>
        </section>
      </aside>
    </div>
  </main>;
}
