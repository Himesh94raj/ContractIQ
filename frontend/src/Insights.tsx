import { useState } from "react";
import {
  displayDate,
  status,
  download,
  type Doc,
  type Source,
  type Review,
} from "./api";

export type Change = {
  kind: "Added" | "Edited" | "Removed";
  parts: [string, string][];
  sources: (Source | null)[];
};
export function Redlines({
  rows,
  open,
  docs,
}: {
  rows: Change[];
  open: (s: Source) => void;
  docs: Doc[];
}) {
  const [filter, setFilter] = useState("All");
  const visible = rows.filter((r) => filter === "All" || r.kind === filter);
  const title = docs.map((d) => d.title + " v" + d.version).join(" → ");
  return (
    <section className="changes">
      <h3>{title}</h3>
      <p>
        Deletions from A are struck through. Additions in B are underlined.
        Check unmatched passages against the PDFs.
      </p>
      <div className="row filters">
        {["All", "Edited", "Added", "Removed"].map((k) => (
          <button
            className="secondary"
            key={k}
            aria-pressed={filter === k}
            onClick={() => setFilter(k)}
          >
            {k} ·{" "}
            {k === "All"
              ? rows.length
              : rows.filter((r) => r.kind === k).length}
          </button>
        ))}
        <button
          disabled={!visible.length}
          className="text-button"
          onClick={() =>
            download(
              "ContractIQ-redline.txt",
              title +
                "\n[-removed-] {+added+}\n" +
                visible
                  .map(
                    (r) =>
                      r.kind +
                      " · " +
                      r.sources
                        .map((s, i) =>
                          s ? (i ? "B" : "A") + " p. " + s.page : "",
                        )
                        .filter(Boolean)
                        .join(" → ") +
                      "\n" +
                      r.parts
                        .map(([k, v]) =>
                          k === "delete"
                            ? "[-" + v + "-]"
                            : k === "insert"
                              ? "{+" + v + "+}"
                              : v,
                        )
                        .join(""),
                  )
                  .join("\n\n"),
            )
          }
        >
          Export changes
        </button>
      </div>
      {!visible.length && (
        <p>
          {rows.length
            ? "No changes in this category."
            : "No differences found in the aligned text."}
        </p>
      )}
      {visible.map((r, i) => (
        <article className="panel" key={i}>
          <div className="row spread">
            <strong>{r.kind}</strong>
            <div className="row">
              {r.sources.map(
                (s, j) =>
                  s && (
                    <button
                      className="text-button"
                      key={j}
                      onClick={() => open(s)}
                    >
                      {j ? "B" : "A"} · Page {s.page}
                    </button>
                  ),
              )}
            </div>
          </div>
          <p>
            {r.parts.map(([k, v], j) =>
              k === "delete" ? (
                <del key={j}>{v}</del>
              ) : k === "insert" ? (
                <ins key={j}>{v}</ins>
              ) : (
                v
              ),
            )}
          </p>
        </article>
      ))}
    </section>
  );
}
export function Analytics({
  docs,
  history,
  open,
}: {
  docs: Doc[];
  history: Review[];
  open: (d: Doc) => void;
}) {
  const [scope, setScope] = useState("All");
  const list = docs.filter(
    (d) => scope === "All" || (scope === "Samples" ? d.sample : !d.sample),
  );
  const reviews = history.filter((r) => list.some((d) => r.ids.includes(d.id)));
  const deadlines = list
    .filter((d) => d.expiry)
    .sort((a, b) => a.expiry.localeCompare(b.expiry));
  const screens = list
    .map((d) =>
      reviews.find((r) => r.mode === "Risk screening" && r.ids[0] === d.id),
    )
    .filter((r): r is Review => !!r);
  const topics = new Map<string, number>();
  screens.forEach((r) =>
    new Set(
      r.sources.map((s) => s.claim?.split(" · ")[1]?.split(".")[0] || "Other"),
    ).forEach((t) => topics.set(t, (topics.get(t) || 0) + 1)),
  );
  return (
    <section className="content subpage analytics">
      <h1>Analytics</h1>
      <p>
        Current indexed versions and their reviews in the latest 60 history
        entries. Expiry dates come from contract metadata.
      </p>
      <div className="row filters">
        {["All", "Uploads", "Samples"].map((k) => (
          <button
            key={k}
            className="secondary"
            aria-pressed={scope === k}
            onClick={() => setScope(k)}
          >
            {k}
          </button>
        ))}
      </div>
      <div className="metrics">
        {[
          ["Contracts", list.length],
          [
            "Expiring in 60 days",
            list.filter((d) => status(d) === "Expiring soon").length,
          ],
          ["Reviews", reviews.length],
          ["Risk screens", screens.length],
        ].map(([label, n]) => (
          <div key={label} className="panel">
            <small>{label}</small>
            <strong>{n}</strong>
          </div>
        ))}
      </div>
      <div className="pair">
        <div className="panel">
          <h3>Risk topics</h3>
          <p>
            Contracts flagged in the latest saved screen per file, including
            possible matches.
          </p>
          {!screens.length ? (
            <p>Run Screen contract risks on a PDF to see results here.</p>
          ) : !topics.size ? (
            <p>No flags in saved screens.</p>
          ) : (
            Array.from(topics)
              .sort((a, b) => b[1] - a[1])
              .map(([label, n]) => (
                <div className="bar" key={label}>
                  <div className="row spread">
                    {label}
                    <strong>
                      {n} / {screens.length}
                    </strong>
                  </div>
                  <progress value={n} max={screens.length} />
                </div>
              ))
          )}
        </div>
        <div className="panel">
          <h3>Expiry calendar</h3>
          <p>{list.length - deadlines.length} without a recorded date</p>
          {deadlines.map((d) => (
            <button key={d.id} className="due" onClick={() => open(d)}>
              <strong>{d.title}</strong>
              <small>
                {displayDate(d.expiry)} · {status(d)}
              </small>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
