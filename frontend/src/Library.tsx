import { useState } from "react";
import {
  Search,
  Plus,
  SlidersHorizontal,
  Ellipsis,
  ChevronDown,
  ArrowDown,
  ArrowUp,
  Check,
  Download,
  Trash2,
  FilePlus2,
  Pencil,
  FolderOpen,
  X,
  RefreshCw,
  ScanLine,
  Shapes,
  Orbit,
  Layers3,
  Triangle,
  House,
  Building2,
  Asterisk,
} from "lucide-react";
import { type Doc, status, displayDate, filePath } from "./api";
import { FileIcon } from "./ui";
type Props = { docs: Doc[]; action: (a: string, d?: Doc) => void };
const choices = [
  "All statuses",
  "Active",
  "Expiring soon",
  "Expired",
  "Indexed",
  "Indexing",
  "Needs attention",
];
const marks = [Building2, Asterisk, Shapes, Orbit, Layers3, Triangle, House];
export function Status({ d }: { d: Doc }) {
  let st = status(d);
  return (
    <span className={"status s" + choices.indexOf(st)}>
      <i />
      {st}
    </span>
  );
}
export default function Library({ docs, action }: Props) {
  const [search, setSearch] = useState(""),
    [filter, setFilter] = useState(choices[0]),
    [menu, setMenu] = useState("");
  const [sort, setSort] = useState(""),
    [asc, setAsc] = useState(true);
  const rows = docs
    .filter(
      (d) =>
        (filter === choices[0] || status(d) === filter) &&
        [d.title, d.party]
          .join(" ")
          .toLowerCase()
          .includes(search.toLowerCase()),
    )
    .sort((a, b) => {
      const val = (d: Doc) =>
        sort === "Status"
          ? status(d)
          : sort === "Expiry date"
            ? d.expiry || "9999"
            : sort === "Counterparty"
              ? d.party
              : d.title;
      return sort ? (asc ? 1 : -1) * val(a).localeCompare(val(b)) : 0;
    });
  const toggle = (m: string) => setMenu(menu === m ? "" : m);
  const click = (a: string, d?: Doc) => {
    setMenu("");
    action(a, d);
  };
  return (
    <section className="content library">
      <div className="row spread tools">
        <h2>
          Contracts <span className="count">{docs.length}</span>
        </h2>
        <div className="row actions">
          <div className="search">
            <Search />
            <input
              placeholder="Search contracts"
              aria-label="Search contracts"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {search && (
              <button aria-label="Clear search" onClick={() => setSearch("")}>
                <X />
              </button>
            )}
          </div>
          <div className="relative">
            <button
              className={"secondary " + (filter !== choices[0] ? "on" : "")}
              aria-label="Filter contracts"
              onClick={() => toggle("filter")}
            >
              <SlidersHorizontal />
              <span>{filter === choices[0] ? "Filter" : filter}</span>
            </button>
            {menu === "filter" && (
              <div className="pop">
                {choices.map((v) => (
                  <button
                    key={v}
                    onClick={() => {
                      setFilter(v);
                      setMenu("");
                    }}
                  >
                    {v}
                    {filter === v && <Check />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <button className="primary" onClick={() => click("upload")}>
            <Plus />
            Upload<span> contract</span>
          </button>
        </div>
      </div>
      {menu && (
        <button
          aria-label="Dismiss menu"
          className="shield"
          onClick={() => setMenu("")}
        />
      )}
      <div className="sheet">
        <div className="docline table-head">
          {["Contract name", "Counterparty", "Expiry date", "Status"].map(
            (label) => {
              const Icon =
                sort === label ? (asc ? ArrowUp : ArrowDown) : ChevronDown;
              return (
                <button
                  key={label}
                  onClick={() => {
                    setAsc(sort === label ? !asc : true);
                    setSort(label);
                  }}
                >
                  {label}
                  <Icon size={13} />
                </button>
              );
            },
          )}
        </div>
        {rows.map((d, i) => {
          const Mark = marks[d.sample || 0],
            ready = d.state === "ready";
          return (
            <div
              className="docline record"
              key={d.id}
              style={{ animationDelay: Math.min(i, 10) * 32 + "ms" }}
              onClick={() => click(ready ? "open" : "progress", d)}
            >
              <button className="doc-title" title={d.title}>
                <FileIcon />
                <span>
                  <b>{d.title}</b>
                  <small>
                    {ready
                      ? d.pages + " page" + (d.pages === 1 ? "" : "s")
                      : d.error || "Processing PDF"}
                    {d.version > 1 ? " · v" + d.version : ""}
                  </small>
                </span>
              </button>
              <span className="party">
                {d.party && (
                  <Mark size={20} className={"brand b" + (d.sample || 0)} />
                )}
                <span>{d.party || "—"}</span>
              </span>
              <span className="expiry">{displayDate(d.expiry)}</span>
              <Status d={d} />
              <div
                className="relative more"
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  aria-label={"Options for " + d.title}
                  className="icon"
                  onClick={() => toggle(d.id)}
                >
                  <Ellipsis />
                </button>
                {menu === d.id && (
                  <div className={"pop " + (i > 1 ? "above" : "")}>
                    {ready && (
                      <button onClick={() => click("open", d)}>
                        <FolderOpen />
                        Open contract
                      </button>
                    )}
                    <button onClick={() => click("edit", d)}>
                      <Pencil />
                      Edit details
                    </button>
                    {ready && (
                      <>
                        <button onClick={() => click("version", d)}>
                          <FilePlus2 />
                          Upload new version
                        </button>
                        <a
                          href={filePath(d.id)}
                          download={d.title + ".pdf"}
                          onClick={() => setMenu("")}
                        >
                          <Download />
                          Download
                        </a>
                      </>
                    )}
                    {d.retry && (
                      <button onClick={() => click("retry", d)}>
                        <RefreshCw />
                        Retry indexing
                      </button>
                    )}
                    <button
                      className="danger"
                      onClick={() => click("delete", d)}
                    >
                      <Trash2 />
                      Delete version
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
        {!rows.length && (
          <div className="empty">
            <ScanLine />
            <h3>{docs.length ? "No matches" : "Your library is empty"}</h3>
            {docs.length ? (
              <button
                onClick={() => {
                  setSearch("");
                  setFilter(choices[0]);
                }}
              >
                Clear search and filters
              </button>
            ) : (
              <button onClick={() => click("upload")}>
                Upload your first PDF
              </button>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
