import AdminSidebar from "./AdminSidebar";

export default function AdminLayout({ activeSection, onSelectSection, pendingCount, children }) {
  return (
    <div className="mx-auto flex min-h-[calc(100vh-65px)] max-w-7xl flex-col lg:flex-row">
      <AdminSidebar
        activeSection={activeSection}
        onSelect={onSelectSection}
        pendingCount={pendingCount}
      />
      <main className="min-w-0 flex-1 bg-slate-50 p-4 sm:p-6 lg:p-8">{children}</main>
    </div>
  );
}
