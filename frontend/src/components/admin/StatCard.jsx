export default function StatCard({ label, value, icon: Icon, accent = false }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        {Icon && (
          <span
            className={`flex h-8 w-8 items-center justify-center rounded-lg ${
              accent ? "bg-teal-50 text-teal-700" : "bg-slate-100 text-slate-600"
            }`}
          >
            <Icon className="h-4 w-4" />
          </span>
        )}
      </div>
      <p className="mt-2 text-2xl font-bold text-slate-900">{value ?? "—"}</p>
    </div>
  );
}
