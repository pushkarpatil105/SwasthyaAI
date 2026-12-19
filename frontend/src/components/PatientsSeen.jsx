import { Users } from "lucide-react";

export default function PatientsSeen({ count, visits }) {
  if (!Number.isInteger(count)) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5 text-sm font-semibold text-teal-800"
      title="Unique patients with completed consultations on SwasthyaAI">
      <Users size={16} aria-hidden="true" />
      <span>{count.toLocaleString()} {count === 1 ? "patient" : "patients"} seen</span>
      {Number.isInteger(visits) && (
        <span className="font-normal text-slate-600">
          · {visits.toLocaleString()} completed {visits === 1 ? "visit" : "visits"}
        </span>
      )}
    </span>
  );
}
