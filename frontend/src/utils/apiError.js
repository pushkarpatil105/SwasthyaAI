/**
 * Extract a user-safe error message from an Axios error or DRF response payload.
 * Never exposes raw HTML error pages, tracebacks, or character-indexed strings.
 */

function isHtmlString(value) {
  if (typeof value !== "string") return false;
  const trimmed = value.trim().toLowerCase();
  return (
    trimmed.startsWith("<!doctype") ||
    trimmed.startsWith("<html") ||
    trimmed.includes("<head>") ||
    trimmed.includes("<body>") ||
    /<[a-z][\s\S]*>/i.test(trimmed)
  );
}

function flattenErrorValue(val) {
  if (val == null) return "";
  if (typeof val === "string") return isHtmlString(val) ? "" : val;
  if (Array.isArray(val)) {
    return val.map(flattenErrorValue).filter(Boolean).join(" ");
  }
  if (typeof val === "object") {
    return Object.entries(val)
      .map(([k, v]) => {
        const msg = flattenErrorValue(v);
        if (!msg) return "";
        return k === "non_field_errors" || k === "detail" ? msg : `${k}: ${msg}`;
      })
      .filter(Boolean)
      .join(" | ");
  }
  return String(val);
}

export function extractApiError(
  err,
  fallbackMessage = "Unable to complete the request due to a server error. Please try again or contact support."
) {
  if (!err) return fallbackMessage;

  // Network error (no HTTP response received)
  if (!err.response) {
    return "Network error: unable to reach the server. Please check your connection and try again.";
  }

  const { status, data, headers } = err.response;
  const contentType = String(headers?.["content-type"] || "").toLowerCase();

  if (contentType.includes("text/html") || isHtmlString(data)) {
    return fallbackMessage;
  }

  if (typeof data === "string") {
    const trimmed = data.trim();
    if (!trimmed || status >= 500) return fallbackMessage;
    return trimmed.length > 300 ? `${trimmed.slice(0, 300)}...` : trimmed;
  }

  if (data && typeof data === "object") {
    if (typeof data.detail === "string" && data.detail.trim()) {
      return isHtmlString(data.detail) ? fallbackMessage : data.detail;
    }
    const formatted = flattenErrorValue(data);
    if (formatted) return formatted;
  }

  if (status >= 500) {
    return fallbackMessage;
  }

  return fallbackMessage;
}

export function extractFieldErrors(err) {
  const data = err?.response?.data;
  if (!data || typeof data !== "object" || Array.isArray(data) || isHtmlString(data)) {
    return {};
  }
  const fields = {};
  for (const [key, val] of Object.entries(data)) {
    if (key === "detail" || key === "non_field_errors") continue;
    const msg = flattenErrorValue(val);
    if (msg) fields[key] = msg;
  }
  return fields;
}
