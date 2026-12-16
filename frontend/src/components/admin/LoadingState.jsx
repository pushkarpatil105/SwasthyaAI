export default function LoadingState({ message = "Loading data..." }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
      {message}
    </div>
  );
}
