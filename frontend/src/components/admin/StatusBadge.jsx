const STATUS_STYLES = {
  PENDING: "border-amber-200 bg-amber-50 text-amber-800",
  APPROVED: "border-teal-200 bg-teal-50 text-teal-800",
  REJECTED: "border-red-200 bg-red-50 text-red-800",
  ACCEPTED: "border-teal-200 bg-teal-50 text-teal-800",
  DECLINED: "border-red-200 bg-red-50 text-red-800",
  CANCELLED: "border-slate-200 bg-slate-100 text-slate-700",
  COMPLETED: "border-blue-200 bg-blue-50 text-blue-800",
  ACTIVE: "border-teal-200 bg-teal-50 text-teal-800",
  INACTIVE: "border-slate-200 bg-slate-100 text-slate-600",
};

export default function StatusBadge({ status }) {
  const key = String(status || "").toUpperCase();
  const cls = STATUS_STYLES[key] || "border-slate-200 bg-slate-100 text-slate-700";
  return (
    <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {status}
    </span>
  );
}
