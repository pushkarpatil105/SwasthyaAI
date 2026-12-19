import { Users } from "lucide-react";

export default function ConsultationCount({ count }) {
  if (!Number.isInteger(count)) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5 text-sm font-semibold text-teal-800"
      title="Completed consultations on SwasthyaAI, including repeat visits">
      <Users size={16} aria-hidden="true" />
      <span>{count.toLocaleString()} {count === 1 ? "consultation" : "consultations"}</span>
    </span>
  );
}
