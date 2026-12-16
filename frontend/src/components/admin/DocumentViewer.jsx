import { useState } from "react";
import { Download, Eye, FileText } from "lucide-react";
import apiClient from "../../api/client";
import EmptyState from "./EmptyState";
import ErrorState from "./ErrorState";

export default function DocumentViewer({ doctorId, documents }) {
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  async function fetchBlob(doc, preview = false) {
    setError("");
    setBusyId(doc.id);
    try {
      const res = await apiClient.get(
        `/profiles/admin/doctors/${doctorId}/documents/${doc.id}/download/`,
        { responseType: "blob" }
      );
      const blob = new Blob([res.data], { type: doc.content_type || "application/octet-stream" });
      const url = window.URL.createObjectURL(blob);
      if (preview) {
        window.open(url, "_blank", "noopener,noreferrer");
        setTimeout(() => window.URL.revokeObjectURL(url), 60000);
      } else {
        const link = document.createElement("a");
        link.href = url;
        link.setAttribute("download", doc.original_filename);
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(url);
      }
    } catch {
      setError("Failed to retrieve document. Please verify your admin session.");
    } finally {
      setBusyId(null);
    }
  }

  if (!documents || documents.length === 0) {
    return <EmptyState message="No verification documents submitted yet." />;
  }

  return (
    <div className="space-y-2.5">
      {error && <ErrorState message={error} />}
      {documents.map((doc) => (
        <div
          key={doc.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm"
        >
          <div className="flex items-center gap-2.5">
            <FileText className="h-4 w-4 text-teal-700" />
            <div>
              <p className="font-medium text-slate-900">{doc.original_filename}</p>
              <p className="text-xs text-slate-500">
                {doc.document_type} · {(doc.file_size / 1024).toFixed(1)} KB ·{" "}
                {doc.verification_status}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={busyId === doc.id}
              onClick={() => fetchBlob(doc, true)}
              className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              <Eye className="h-3.5 w-3.5" />
              View
            </button>
            <button
              type="button"
              disabled={busyId === doc.id}
              onClick={() => fetchBlob(doc, false)}
              className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              Download
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
