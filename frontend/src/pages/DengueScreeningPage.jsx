import { useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  History,
  ShieldAlert,
} from "lucide-react";
import apiClient from "../api/client";

const SYMPTOM_FIELDS = [
  { key: "Headache", label: "Headache" },
  { key: "Retro_Orbital_Pain", label: "Pain behind the eyes (retro-orbital pain)" },
  { key: "Muscle_Pain", label: "Muscle pain or body aches" },
  { key: "Joint_Pain", label: "Joint pain" },
  { key: "Skin_Rash", label: "Skin rash" },
  { key: "Nausea_Vomiting", label: "Nausea or vomiting" },
  { key: "Abdominal_Pain", label: "Abdominal (stomach) pain" },
  { key: "Fatigue", label: "Unusual fatigue or tiredness" },
  { key: "Bleeding_Gums_Nose", label: "Bleeding gums or nosebleed" },
  { key: "Cough", label: "Cough" },
  { key: "Sore_Throat_Runny_Nose", label: "Sore throat or runny nose" },
  { key: "Diarrhea", label: "Diarrhea" },
  { key: "Chills", label: "Chills" },
  { key: "Persistent_Vomiting", label: "Persistent vomiting" },
  { key: "Mosquito_Exposure", label: "Recent mosquito exposure or bites" },
];

const INITIAL_SYMPTOMS = Object.fromEntries(
  SYMPTOM_FIELDS.map((s) => [s.key, "unknown"])
);

function formatApiError(data) {
  if (!data) return "Screening request failed. Please check your inputs.";
  if (typeof data.detail === "string") return data.detail;
  return Object.entries(data)
    .map(([field, val]) => `${field}: ${Array.isArray(val) ? val.join(" ") : val}`)
    .join(" | ");
}

function RiskBadge({ risk }) {
  const styles = {
    Low: "border-teal-200 bg-teal-50 text-teal-800",
    Moderate: "border-amber-200 bg-amber-50 text-amber-800",
    High: "border-red-200 bg-red-50 text-red-800",
  };
  return (
    <span
      className={`inline-block rounded-full border px-3 py-0.5 text-xs font-semibold ${
        styles[risk] || "border-slate-200 bg-slate-100 text-slate-800"
      }`}
    >
      {risk} model score
    </span>
  );
}

export default function DengueScreeningPage() {
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("Male");
  const [feverDays, setFeverDays] = useState("");
  const [temperature, setTemperature] = useState("");
  const [systolicBp, setSystolicBp] = useState("");
  const [diastolicBp, setDiastolicBp] = useState("");
  const [symptoms, setSymptoms] = useState(INITIAL_SYMPTOMS);
  const urgent = ["Bleeding_Gums_Nose", "Persistent_Vomiting", "Abdominal_Pain"].some(key => symptoms[key] === "yes");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");

  async function loadHistory() {
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const res = await apiClient.get("/screening/dengue/history/");
      setHistory(res.data || []);
    } catch (err) {
      setHistoryError(formatApiError(err.response?.data));
    } finally {
      setHistoryLoading(false);
    }
  }

  useEffect(() => {
    loadHistory();
  }, []);

  function handleSymptomToggle(key, choice) {
    setResult(null);
    setSymptoms((prev) => ({
      ...prev,
      [key]: prev[key] === choice ? "unknown" : choice,
    }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (urgent) return;
    setError("");
    setResult(null);

    const parsedAge = Number(age);
    const parsedFever = Number(feverDays);
    if (!Number.isInteger(parsedAge) || parsedAge < 1 || parsedAge > 100) {
      setError("Age must be a whole number between 1 and 100.");
      return;
    }
    if (!Number.isInteger(parsedFever) || parsedFever < 0 || parsedFever > 60) {
      setError("Fever duration must be a whole number between 0 and 60 days.");
      return;
    }

    const parsedTemp = temperature.trim() === "" ? null : Number(temperature);
    if (parsedTemp !== null && (Number.isNaN(parsedTemp) || parsedTemp < 34 || parsedTemp > 42)) {
      setError("Body temperature must be between 34.0 and 42.0 °C.");
      return;
    }

    const parsedSys = systolicBp.trim() === "" ? null : Number(systolicBp);
    if (parsedSys !== null && (Number.isNaN(parsedSys) || parsedSys < 50 || parsedSys > 250)) {
      setError("Systolic BP must be between 50 and 250 mmHg.");
      return;
    }

    const parsedDia = diastolicBp.trim() === "" ? null : Number(diastolicBp);
    if (parsedDia !== null && (Number.isNaN(parsedDia) || parsedDia < 30 || parsedDia > 160)) {
      setError("Diastolic BP must be between 30 and 160 mmHg.");
      return;
    }

    if (parsedSys !== null && parsedDia !== null && parsedSys <= parsedDia) {
      setError("Systolic BP must be greater than Diastolic BP.");
      return;
    }

    const payload = {
      Age: parsedAge,
      Gender: gender,
      Fever_Duration_Days: parsedFever,
      Body_Temperature_C: parsedTemp,
      Systolic_BP: parsedSys,
      Diastolic_BP: parsedDia,
    };

    for (const { key } of SYMPTOM_FIELDS) {
      const val = symptoms[key];
      payload[key] = val === "yes" ? 1 : val === "no" ? 0 : null;
    }

    setSubmitting(true);
    try {
      const res = await apiClient.post("/screening/dengue/predict/", payload);
      setResult(res.data);
      window.scrollTo(0, 0);
      await loadHistory();
    } catch (err) {
      setError(formatApiError(err.response?.data));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <div className="flex items-center gap-2.5">
          <Activity className="h-6 w-6 text-teal-700" />
          <h1 className="text-2xl font-bold text-slate-900">Dengue Screening Assessment</h1>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          This synthetic model cannot confirm or rule out dengue. Submitting saves your answers to your private history.
        </p>
      </div>

      <p className="mb-5 bg-amber-50 p-4 rounded-xl text-sm text-amber-950">Seek emergency care immediately for belly pain, repeated vomiting, bleeding, difficulty breathing, confusion or other severe symptoms.</p>
      {result && !urgent && (
        <section className="mb-6 rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <RiskBadge risk={result.risk_level} />
              <h2 className="mt-2 text-lg font-bold text-slate-900">
                {result.prediction_label}
              </h2>
              <p className="mt-1 text-sm text-slate-700">
                Reference ID: #{result.assessment_id}
              </p>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{result.disclaimer}</p>
            </div>
          </div>

          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3.5 text-sm text-red-900">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{result.emergency_warning}</p>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <h2 className="text-base font-semibold text-slate-900">1. Demographics &amp; Fever</h2>
            <div className="mt-3 grid gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Age (years)</label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  required
                  value={age}
                  onChange={(e) => setAge(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Gender</label>
                <select
                  value={gender}
                  onChange={(e) => setGender(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                >
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Fever duration (days)
                </label>
                <input
                  type="number"
                  min={0}
                  max={60}
                  required
                  value={feverDays}
                  onChange={(e) => setFeverDays(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div>
            <h2 className="text-base font-semibold text-slate-900">
              2. Vitals (Optional — leave blank if unavailable)
            </h2>
            <div className="mt-3 grid gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Body Temperature (°C)
                </label>
                <input
                  type="number"
                  step="0.1"
                  min={34}
                  max={42}
                  placeholder="e.g. 38.8"
                  value={temperature}
                  onChange={(e) => setTemperature(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Systolic BP (mmHg)
                </label>
                <input
                  type="number"
                  min={50}
                  max={250}
                  placeholder="e.g. 120"
                  value={systolicBp}
                  onChange={(e) => setSystolicBp(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Diastolic BP (mmHg)
                </label>
                <input
                  type="number"
                  min={30}
                  max={160}
                  placeholder="e.g. 80"
                  value={diastolicBp}
                  onChange={(e) => setDiastolicBp(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-base font-semibold text-slate-900">
                3. Symptoms &amp; Exposure
              </h2>
              <p className="text-xs text-slate-500">
                Select Yes or No. Tap a selected option again to clear (leave unanswered).
              </p>
            </div>
            <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
              {SYMPTOM_FIELDS.map(({ key, label }) => {
                const value = symptoms[key];
                const labelId = `symptom-label-${key}`;
                return (
                  <div
                    key={key}
                    className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5"
                  >
                    <span id={labelId} className="text-sm font-medium text-slate-800">
                      {label}
                    </span>
                    <div
                      role="group"
                      aria-labelledby={labelId}
                      className="inline-flex shrink-0 rounded-lg border border-slate-300 bg-white p-0.5"
                    >
                      <button
                        type="button"
                        aria-pressed={value === "yes"}
                        onClick={() => handleSymptomToggle(key, "yes")}
                        className={`min-w-[52px] rounded-md px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-teal-700/40 ${
                          value === "yes"
                            ? "bg-teal-700 text-white shadow-sm"
                            : "text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        Yes
                      </button>
                      <button
                        type="button"
                        aria-pressed={value === "no"}
                        onClick={() => handleSymptomToggle(key, "no")}
                        className={`min-w-[52px] rounded-md px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-slate-500/40 ${
                          value === "no"
                            ? "bg-slate-800 text-white shadow-sm"
                            : "text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        No
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {urgent && <p role="alert" className="font-bold text-red-800">Seek emergency medical care now. Don’t wait for screening.</p>}
          <button
            type="submit"
            disabled={submitting || urgent}
            className="rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {submitting ? "Running Screening..." : "Submit Dengue Screening"}
          </button>
        </form>
      </section>

      <section className="mt-8 rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-teal-700" />
          <h2 className="text-base font-semibold text-slate-900">Your Screening History</h2>
        </div>

        {historyLoading ? (
          <p className="mt-3 text-sm text-slate-600">Loading screening history...</p>
        ) : historyError ? (
          <p className="mt-3 text-sm text-red-700">{historyError}</p>
        ) : history.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No screening assessments recorded yet.</p>
        ) : (
          <div className="mt-4 space-y-2.5">
            {history.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-semibold text-slate-900">{item.prediction_label}</p>
                  <p className="text-xs text-slate-500">
                    Ref #{item.id} ·{" "}
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>
                <RiskBadge risk={item.risk_level} />
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
