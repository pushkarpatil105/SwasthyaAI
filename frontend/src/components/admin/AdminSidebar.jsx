import {
  Calendar,
  ClipboardCheck,
  History,
  LayoutDashboard,
  Stethoscope,
  Users,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "verification", label: "Doctor Verification", icon: ClipboardCheck },
  { id: "doctors", label: "All Doctors", icon: Stethoscope },
  { id: "patients", label: "Patients", icon: Users },
  { id: "consultations", label: "Consultations", icon: Calendar },
  { id: "audits", label: "Verification Audits", icon: History },
];

export default function AdminSidebar({ activeSection, onSelect, pendingCount = 0 }) {
  return (
    <aside className="w-full shrink-0 border-b border-slate-200 bg-white lg:w-64 lg:border-b-0 lg:border-r">
      <div className="p-4">
        <p className="px-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Administration
        </p>
        <nav className="mt-2 flex flex-wrap gap-1 lg:flex-col">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activeSection === id;
            return (
              <button
                key={id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => onSelect(id)}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  active
                    ? "bg-teal-700 text-white shadow-sm"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </span>
                {id === "verification" && pendingCount > 0 && (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                    {pendingCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>
    </aside>
  );
}
