export const metrics = [
  { name:"Blood pressure", keys:["systolic","diastolic"], unit:"mmHg", colors:["#195fee","#08918a"], guide:"https://www.who.int/news-room/fact-sheets/detail/hypertension"},
  { name:"Blood glucose", keys:["glucose"], unit:"mg/dL", colors:["#8b5cd5"], guide:"https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis"},
  { name:"Weight", keys:["weight"], unit:"kg", colors:["#02859a"]},
  { name:"Body mass index", keys:["bmi"], unit:"kg/m²", colors:["#3862cb"]},
  { name:"Lab HbA1c", keys:["a1c"], unit:"%", colors:["#bc5a10"], guide:"https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis"},
  { name:"Lab eGFR", keys:["egfr"], unit:"mL/min/1.73 m²", colors:["#008566"], guide:"https://www.niddk.nih.gov/health-information/kidney-disease/chronic-kidney-disease-ckd/tests-diagnosis"},
];

export function localTime(date = new Date()) {
  return new Date(date.getTime() - date.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

export const display = (metric, row) => metric.keys.map(k => Number(row[k])).join("/");

export function pressureReview(rows) {
  const high = row => row.systolic >= 140 || row.diastolic >= 90;
  const latest = rows[0];
  if (latest.systolic >= 180 || latest.diastolic >= 120)
    return "Very high reading. If current, seek urgent medical advice now. With chest pain, confusion, vision changes, severe headache or trouble breathing, seek emergency care immediately.";
  if (high(latest)) {
    const days = new Set(rows.slice(0,10).filter(high).map(row => localTime(new Date(row.measured_at)).slice(0,10)));
    return days.size >= 2 ? "High readings on multiple days. Ask a clinician to evaluate for hypertension." : "High reading. Ask a clinician about repeat measurement.";
  }
}

export function labReview(key, row) {
  if (key === "a1c") {
    if (Number(row.a1c) >= 6.5) return "In the diabetes screening range. Arrange a clinician review for confirmation.";
    if (Number(row.a1c) >= 5.7) return "In the prediabetes screening range. Ask a clinician about follow-up testing.";
  }
  if (key === "egfr" && Number(row.egfr) < 60)
    return "Discuss this kidney filtration estimate and repeat testing with your doctor. One reading cannot establish chronic disease.";
}
