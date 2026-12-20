export type Doc = {
  id: string;
  family: string;
  version: number;
  title: string;
  party: string;
  expiry: string;
  created: string;
  pages: number;
  size: number;
  state: string;
  sample: number | null;
  error: string;
  retry: boolean;
};
export type Source = {
  id: string;
  doc: string;
  title: string;
  party: string;
  version: number;
  clause: string;
  heading: string;
  page: number;
  box: number[] | null;
  quote: string;
  claim?: string;
};
export type Review = {
  parent?: string;
  search_query?: string;
  id: string;
  question: string;
  mode: string;
  sources: Source[];
  note: string;
  ids: string[];
  created: string;
  ms: number;
};
export type User = {
  name: string;
  email: string | null;
  ai: boolean;
  demo: boolean;
  hosted: boolean;
  temporary: boolean;
  limits: { mb: number; pages: number; scans: number; versions: number };
  encoder: string;
};
export type Comparison = {
  topic: string;
  same: boolean;
  sources: (Source | null)[];
};
export const filePath = (id: string) => "/api/contracts/" + id + "/file";
export function displayDate(input: string) {
  return input
    ? new Date(input.slice(0, 10) + "T12:00:00").toLocaleDateString("en-US", {
        month: "short",
        year: "numeric",
        day: "numeric",
      })
    : "—";
}
export function status(d: Doc) {
  if (d.state !== "ready") return d.retry ? "Needs attention" : "Indexing";
  if (!d.expiry) return "Indexed";
  const days =
    (new Date(d.expiry + "T23:59:59").getTime() - Date.now()) / 86400000;
  return days < 0 ? "Expired" : days < 60 ? "Expiring soon" : "Active";
}
export async function api<T>(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
): Promise<T> {
  const data = body instanceof FormData;
  const response = await fetch("/api/" + path, {
    method,
    headers: {
      "X-ContractIQ": "1",
      ...(data ? {} : { "Content-Type": "application/json" }),
    },
    body: data ? body : JSON.stringify(body),
  });
  if (response.status === 401 && !path.startsWith("auth/")) {
    window.location.reload();
    throw new Error("Session expired. Reopening your workspace…");
  }
  const r = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(
      typeof r?.detail === "string"
        ? r.detail
        : response.status === 429
          ? "Too many requests. Try again in a minute."
          : response.status === 422
            ? "Check the entered values."
            : "Request failed. Please try again.",
    );
  return r;
}
export function download(name: string, content: string) {
  const href = URL.createObjectURL(
    new Blob([content], { type: "text/markdown" }),
  );
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 2000);
}
export function reference(s: Source) {
  return "Page " + s.page + (s.clause ? " · § " + s.clause : "");
}
export function markdown(r: Review) {
  return [
    "# " + r.question,
    r.mode,
    r.note,
    ...r.sources.map((s) =>
      [
        s.claim,
        "> " + s.quote,
        s.title + " · v" + s.version + " · " + reference(s),
      ]
        .filter(Boolean)
        .join("\n\n"),
    ),
  ]
    .filter(Boolean)
    .join("\n\n");
}
