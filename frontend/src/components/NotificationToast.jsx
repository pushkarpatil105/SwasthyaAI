import { useEffect } from "react";
import { Bell, X } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";

const durationMs = 3000;

export default function NotificationToast({ item, onDismiss }) {
  const reduceMotion = useReducedMotion();
  useEffect(() => {
    const timer = setTimeout(() => onDismiss(item.id), durationMs);
    return () => clearTimeout(timer);
  }, [item.id, onDismiss]);

  return (
    <motion.aside
      aria-label="New notification"
      initial={reduceMotion ? false : { x: 24, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      transition={{ duration: 0.16 }}
      className="fixed right-4 top-24 z-[90] flex w-[min(23rem,calc(100vw-2rem))] items-start gap-3 overflow-hidden rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-xl sm:right-6"
    >
      <div aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-teal-100">
        <motion.div className="h-full origin-left bg-teal-600"
          initial={{ scaleX: 1 }} animate={{ scaleX: 0 }}
          transition={{ duration: durationMs / 1000, ease: "linear" }} />
      </div>
      <span className="rounded-xl bg-teal-50 p-2 text-teal-700">
        <Bell size={18} aria-hidden="true" />
      </span>
      <div role="status" className="min-w-0 flex-1 break-words text-sm">
        <p className="font-bold">{item.title}</p>
        <p className="mt-1 text-slate-600">{item.message}</p>
      </div>
      <button type="button" aria-label="Dismiss notification" onClick={() => onDismiss(item.id)}
        className="-mr-2 -mt-1 rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900">
        <X size={18} />
      </button>
    </motion.aside>
  );
}
