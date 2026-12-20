import { lazy, Suspense, useState, useEffect, useRef } from "react";
import {
  PanelsTopLeft,
  Columns2,
  History,
  ChartColumn,
  CircleHelp,
  Settings2,
  LogIn,
  LogOut,
  UserRound,
  ChevronLeft,
  ChevronRight,
  Plus,
  Trash2,
  LoaderCircle,
  Download,
  BookOpen,
  CalendarClock,
  ReceiptText,
  Scale,
  Upload,
  MessageSquare,
  Check,
  Copy,
  ArrowUpRight,
} from "lucide-react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import {
  api,
  download,
  displayDate,
  markdown,
  type Doc,
  type Source,
  type User,
  type Review,
  type Comparison,
} from "./api";
import {
  Modal,
  DropForm,
  AccountForm,
  Composer,
  Evidence,
  Settings,
} from "./ui";
import { Analytics, Redlines, type Change } from "./Insights";
import Library from "./Library";
import { Waves } from "./Waves";
import "./style.css";

const Pdf = lazy(() => import("./Pdf"));
const tabs = [
  { name: "Workspace", icon: PanelsTopLeft },
  { name: "Compare", icon: Columns2 },
  { name: "Analytics", icon: ChartColumn },
  { name: "History", icon: History },
];
const prompts = [
  {
    title: "Termination clauses",
    q: "What is the termination notice period?",
    icon: Scale,
  },
  {
    title: "Payment terms",
    q: "What are the payment terms?",
    icon: ReceiptText,
  },
  {
    title: "Renewal dates",
    q: "What are the renewal terms and expiry dates?",
    icon: CalendarClock,
  },
];
const titles: Record<string, string> = {
  help: "Using ContractIQ",
  settings: "Answer settings",
  upload: "Upload contract",
  version: "Add a new version",
  edit: "Edit contract details",
  delete: "Delete this version?",
  clear: "Clear history?",
  login: "Sign in",
  register: "Create account",
  progress: "Indexing status",
};
function saveComparison(rows: Comparison[], docs: Doc[]) {
  const md = rows
    .map(
      (row) =>
        "## " +
        row.topic +
        "\n\n" +
        row.sources
          .map(
            (s, i) =>
              "### " +
              docs[i].title +
              " · v" +
              docs[i].version +
              "\n\n" +
              (s
                ? s.quote +
                  "\n\nPage " +
                  s.page +
                  (s.clause ? " · § " + s.clause : "")
                : "No matching passage"),
          )
          .join("\n\n"),
    )
    .join("\n\n");
  download("ContractIQ-comparison.md", "# Contract comparison\n\n" + md);
}
function App() {
  const [user, setUser] = useState<User>(),
    [docs, setDocs] = useState<Doc[]>([]),
    [page, setPage] = useState("Workspace"),
    [menu, setMenu] = useState(false);
  const [modal, setModal] = useState(""),
    [target, setTarget] = useState<Doc>(),
    [scope, setScope] = useState(""),
    [ai, setAi] = useState(false);
  const [history, setHistory] = useState<Review[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false);
  const [historyState, setHistoryState] = useState<
    "loading" | "ready" | "error"
  >("loading");
  const [result, setResult] = useState<Review>(),
    [selected, setSelected] = useState<Source>(),
    [doc, setDoc] = useState<Doc>(),
    [asking, setAsking] = useState("");
  const [pair, setPair] = useState<string[]>([]),
    [comparison, setComparison] = useState<Comparison[]>([]),
    [different, setDifferent] = useState(false);
  const [previous, setPrevious] = useState("Workspace"),
    [copied, setCopied] = useState(false),
    [mobilePdf, setMobilePdf] = useState(false);
  const [changes, setChanges] = useState<Change[]>();
  const [thread, setThread] = useState<Review[]>([]);
  const valid = docs.filter((d) => d.state === "ready");
  const current = valid.filter(
    (d) => !valid.some((x) => x.family === d.family && x.version > d.version),
  );
  const scoped = scope ? valid.filter((d) => d.id === scope) : current;
  const ids = pair.length ? pair : valid.slice(0, 2).map((d) => d.id);
  const pairDocs = ids
    .map((id) => valid.find((d) => d.id === id)!)
    .filter(Boolean);
  const revision = useRef(0);
  const afterSignup = useRef("");
  function report(err: unknown) {
    setError((err as Error).message || "Something went wrong.");
  }
  async function refresh() {
    const files = await api<Doc[]>("contracts");
    setDocs(files);
    if (scope && !files.some((d) => d.id === scope)) setScope("");
    if (pair.some((id) => !files.some((d) => d.id === id))) setPair([]);
    return files;
  }
  async function init() {
    try {
      setError("");
      setUser(await api<User>("auth/session", {}));
      await refresh();
      setReady(true);
    } catch (e) {
      report(e);
    }
  }
  useEffect(() => {
    void init();
  }, []);
  const indexing = docs.some((d) => ["queued", "processing"].includes(d.state));
  useEffect(() => {
    if (indexing) {
      const timer = setInterval(() => void refresh().catch(report), 1400);
      return () => clearInterval(timer);
    }
  }, [indexing, scope]);
  useEffect(() => {
    function handle(e: KeyboardEvent) {
      if (e.key === "Escape") setMenu(false);
    }
    window.addEventListener("keydown", handle);
    return () => window.removeEventListener("keydown", handle);
  }, []);
  useEffect(() => {
    if (error && ready) {
      let t = setTimeout(() => setError(""), 6000);
      return () => clearTimeout(t);
    }
  }, [error, ready]);
  function navigate(tab: string) {
    revision.current++;
    setBusy(false);
    setMenu(false);
    setPage(tab);
    setMobilePdf(false);
    window.scrollTo(0, 0);
    if (tab === "History" || tab === "Analytics") {
      const seq = revision.current;
      setHistoryState("loading");
      api<Review[]>("history")
        .then((rows) => {
          if (revision.current !== seq) return;
          setHistory(rows);
          setHistoryState("ready");
        })
        .catch(() => {
          if (revision.current === seq) setHistoryState("error");
        });
    }
  }
  function show(d?: Doc, r?: Review, s?: Source) {
    if (page !== "Review") setPrevious(page);
    navigate("Review");
    setDoc(d);
    setResult(r);
    const prior: Review[] = [];
    let next = r?.parent;
    while (next && prior.length < 59) {
      const item = history.find((x) => x.id === next);
      if (!item) break;
      prior.unshift(item);
      next = item.parent;
    }
    setThread(prior);
    setSelected(s);
    setAsking("");
    setCopied(false);
  }
  function viewEvidence(s: Source) {
    const d = valid.find((x) => x.id === s.doc);
    if (!d) {
      setError("The cited version is unavailable.");
      return;
    }
    if (page !== "Review") show(d, undefined, s);
    else {
      setDoc(d);
      setSelected({ ...s });
    }
    setMobilePdf(true);
  }
  async function ask(q: string, documents: Doc[], summary = false) {
    if (!documents.length || busy) return;
    if (documents.length > 12) {
      setError(
        "Select a single contract when you have more than 12 current files.",
      );
      return;
    }
    const focus = documents.length === 1 ? documents[0] : undefined;
    const parent =
      page === "Review" &&
      focus &&
      result?.ids.length === 1 &&
      result.ids[0] === focus.id &&
      !summary &&
      !["Extract contract information", "Screen contract risks"].includes(q)
        ? result
        : undefined;
    show(focus);
    if (parent) setThread([...thread, parent].slice(-59));
    setBusy(true);
    setAsking(q);
    const seq = revision.current;
    try {
      const r = await api<Review>("ask", {
        question: q,
        parent: parent?.id,
        ids: documents.map((d) => d.id),
        ai,
        summary,
      });
      if (seq !== revision.current) return;
      setResult(r);
      setSelected(r.sources[0]);
      setDoc(
        focus ||
          documents.find((d) => d.id === r.sources[0]?.doc) ||
          documents[0],
      );
    } catch (e) {
      if (seq === revision.current) {
        navigate("Workspace");
        report(e);
      }
    } finally {
      if (seq === revision.current) setBusy(false);
    }
  }
  async function compare(redline = false) {
    if (pairDocs.length !== 2 || busy) return;
    setPair(ids);
    const seq = ++revision.current;
    setBusy(true);
    try {
      if (redline) {
        const edits = await api<Change[]>("redline", { ids });
        if (seq === revision.current) {
          setComparison([]);
          setChanges(edits);
        }
        return;
      }
      const rows = await api<Comparison[]>("compare", { ids });
      if (seq === revision.current) {
        setComparison(rows);
        setChanges(undefined);
      }
    } catch (e) {
      report(e);
    } finally {
      if (seq === revision.current) setBusy(false);
    }
  }
  function action(a: string, d?: Doc) {
    setMenu(false);
    setTarget(d);
    afterSignup.current = "";
    if (user?.hosted && !user.email && (a === "upload" || a === "version")) {
      afterSignup.current = a;
      setModal("register");
      return;
    }
    if (a === "open") show(d);
    else if (a === "retry" && d)
      api("contracts/" + d.id + "/retry", {})
        .then(refresh)
        .catch(report);
    else setModal(a);
  }
  async function confirm() {
    try {
      if (modal === "clear") {
        await api("history", undefined, "DELETE");
        setHistory([]);
      } else {
        await api("contracts/" + target!.id, undefined, "DELETE");
        await refresh();
        setComparison([]);
        setChanges(undefined);
        setHistory([]);
      }
      setModal("");
    } catch (e) {
      report(e);
    }
  }
  function saveUser(u: User) {
    setUser(u);
    if (modal === "register" && afterSignup.current) {
      setModal(afterSignup.current);
      afterSignup.current = "";
      return;
    }
    setModal("");
    setReady(false);
    window.location.reload();
  }
  if (!ready || !user)
    return (
      <div className="loading">
        <img src="/mark.svg" width="54" alt="" />
        <h2>ContractIQ</h2>
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="primary" onClick={init}>
              Try again
            </button>
          </>
        ) : (
          <>
            <LoaderCircle className="spin" />
            <small>Preparing your workspace…</small>
          </>
        )}
      </div>
    );
  const progress = docs.find((d) => d.id === target?.id);
  return (
    <>
      <header>
        <div className="navbar content">
          <button className="logo" onClick={() => navigate("Workspace")}>
            <img src="/mark.svg" alt="" />
            ContractIQ
          </button>
          <nav>
            {tabs.map(({ name, icon: Icon }) => (
              <button
                key={name}
                aria-current={
                  (page === "Review" ? previous : page) === name
                    ? "page"
                    : undefined
                }
                onClick={() => navigate(name)}
              >
                <Icon />
                {name}
              </button>
            ))}
          </nav>
          <div className="row user-tools">
            {user.hosted && !user.email && (
              <button className="sign-in" onClick={() => action("login")}>
                Sign in
              </button>
            )}
            <button
              className="icon"
              aria-label="Help"
              onClick={() => action("help")}
            >
              <CircleHelp />
            </button>
            <button
              className="avatar"
              onClick={() => setMenu(!menu)}
              aria-label="Account menu"
            >
              {user.email ? user.name.slice(0, 2).toUpperCase() : <UserRound />}
            </button>
            {menu && (
              <>
                <button
                  className="shield"
                  aria-label="Close account menu"
                  onClick={() => setMenu(false)}
                />
                <div className="pop account">
                  <div>
                    <strong>{user.name}</strong>
                    <small>
                      {user.temporary
                        ? "Temporary demo"
                        : user.email || "Guest workspace"}
                    </small>
                  </div>
                  <button onClick={() => action("settings")}>
                    <Settings2 />
                    Answer settings
                  </button>
                  {user.temporary ? (
                    <a
                      href="https://github.com/Himesh94raj/ContractIQ"
                      target="_blank"
                      rel="noreferrer"
                    >
                      <ArrowUpRight />
                      View on GitHub
                    </a>
                  ) : user.email ? (
                    <button
                      onClick={() =>
                        api("auth/logout", {})
                          .then(() => location.reload())
                          .catch(report)
                      }
                    >
                      <LogOut />
                      Sign out
                    </button>
                  ) : (
                    <>
                      <button onClick={() => action("register")}>
                        <Plus />
                        Create account
                      </button>
                      <button onClick={() => action("login")}>
                        <LogIn />
                        Sign in
                      </button>
                    </>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </header>
      <main key={page} className="enter">
        {page === "Workspace" && (
          <>
            <section className="hero">
              <Waves />
              <div className="intro">
                <h1>
                  <span className="stars" aria-hidden>
                    <i />
                    <i />
                    <i />
                  </span>
                  Ask your contracts
                </h1>
                <Composer
                  docs={valid}
                  scope={scope}
                  setScope={setScope}
                  busy={busy}
                  ask={(q) => ask(q, scoped)}
                />
                <div className="pills">
                  {prompts.map(({ title, q, icon: Icon }) => (
                    <button
                      disabled={!scoped.length}
                      onClick={() => ask(q, scoped)}
                      key={title}
                    >
                      <Icon />
                      {title}
                    </button>
                  ))}
                </div>
              </div>
            </section>
            <Library docs={docs} action={action} />
          </>
        )}
        {page === "Review" && (
          <section
            className={"content detail " + (mobilePdf ? "mobile-pdf" : "")}
          >
            <div className="row spread line-title">
              <button className="back" onClick={() => navigate(previous)}>
                <ChevronLeft />
                {previous}
              </button>
              <h3>
                {doc?.title || "Review"}
                {doc && doc.version > 1 ? " · v" + doc.version : ""}
              </h3>
              <button
                className="secondary swap"
                onClick={() => setMobilePdf(!mobilePdf)}
              >
                {mobilePdf ? "Answers" : "View PDF"}
              </button>
              <button
                className="secondary overview"
                disabled={busy || !doc}
                onClick={() =>
                  doc && ask("Summarize the key clauses", [doc], true)
                }
              >
                <BookOpen />
                Overview
              </button>
            </div>
            <div className="split">
              {doc ? (
                <Suspense
                  fallback={
                    <div className="empty">
                      <LoaderCircle className="spin" />
                    </div>
                  }
                >
                  <Pdf key={doc.id} doc={doc} source={selected} />
                </Suspense>
              ) : (
                <div className="empty reader">
                  <LoaderCircle className="spin" />
                </div>
              )}
              <aside>
                <div className="scroll" key={result?.id || asking}>
                  {busy ? (
                    <div className="empty">
                      <LoaderCircle className="spin" />
                      Finding relevant clauses…
                    </div>
                  ) : result ? (
                    <>
                      <div className="row spread">
                        <span className="eyebrow">
                          {result.mode} · {result.ids.length} contract
                          {result.ids.length !== 1 ? "s" : ""}
                        </span>
                        <div className="row">
                          <button
                            className="icon"
                            title="Copy answer"
                            onClick={() =>
                              navigator.clipboard
                                .writeText(markdown(result))
                                .then(() => {
                                  setCopied(true);
                                  setTimeout(() => setCopied(false), 1800);
                                })
                                .catch(report)
                            }
                          >
                            {copied ? <Check /> : <Copy />}
                          </button>
                          <button
                            className="icon"
                            title="Export answer"
                            onClick={() =>
                              download("ContractIQ-review.md", markdown(result))
                            }
                          >
                            <Download />
                          </button>
                        </div>
                      </div>
                      {!!thread.length && (
                        <details className="chatlog">
                          <summary>Earlier messages ({thread.length})</summary>
                          {thread.map((turn, index) => (
                            <button
                              className="turn"
                              key={turn.id}
                              onClick={() => {
                                show(doc, turn, turn.sources[0]);
                                setThread(thread.slice(0, index));
                              }}
                            >
                              {turn.question}
                              <small>
                                {turn.sources[0]?.claim ||
                                  turn.sources[0]?.quote ||
                                  turn.note}
                              </small>
                            </button>
                          ))}
                        </details>
                      )}
                      <h2>{result.question}</h2>
                      {result.search_query && (
                        <small>Search in context · {result.search_query}</small>
                      )}
                      {result.note && <p className="note">{result.note}</p>}
                      {result.sources.map((s, i) => (
                        <Evidence
                          s={s}
                          key={i}
                          active={s.id === selected?.id}
                          open={viewEvidence}
                        />
                      ))}
                    </>
                  ) : (
                    <>
                      <span className="eyebrow">Contract review</span>
                      <h2>Explore this contract</h2>
                      {selected && (
                        <Evidence s={selected} active open={viewEvidence} />
                      )}
                      <p>
                        Choose a topic or ask a question to find the relevant
                        page.
                      </p>
                      <button
                        className="suggest"
                        onClick={() =>
                          doc && ask("Extract contract information", [doc])
                        }
                      >
                        <BookOpen /> Extract contract information{" "}
                        <ChevronRight />
                      </button>
                      <button
                        className="suggest"
                        onClick={() =>
                          doc && ask("Screen contract risks", [doc])
                        }
                      >
                        <Scale /> Screen contract risks <ChevronRight />
                      </button>
                      {[
                        ...prompts,
                        {
                          title: "Contract overview",
                          q: "Summarize the key clauses",
                          icon: BookOpen,
                        },
                      ].map(({ icon: Icon, title, q }, i) => (
                        <button
                          className="suggest"
                          key={q}
                          onClick={() => doc && ask(q, [doc], i === 3)}
                        >
                          <Icon />
                          {title}
                          <ChevronRight />
                        </button>
                      ))}
                    </>
                  )}
                </div>
                <div className="footform">
                  <button
                    className="text-button"
                    onClick={() => action("settings")}
                  >
                    <Settings2 />
                    {ai ? "AI answers" : "Original passages"}
                  </button>
                  {result && doc && (
                    <button className="text-button" onClick={() => show(doc)}>
                      New chat
                    </button>
                  )}
                  <Composer
                    compact
                    docs={doc ? [doc] : []}
                    busy={busy}
                    ask={(q) => doc && ask(q, [doc])}
                  />
                  <small>
                    {doc ? "Searching " + doc.title : "Select a document"}
                  </small>
                </div>
              </aside>
            </div>
          </section>
        )}
        {page === "Compare" && (
          <section className="content subpage">
            <div className="row spread">
              <h1>Compare contracts</h1>
              {comparison.length > 0 && (
                <button
                  className="secondary"
                  onClick={() => saveComparison(comparison, pairDocs)}
                >
                  <Download />
                  Export
                </button>
              )}
            </div>
            <p>
              Review key clauses side by side. Select a passage to see the
              original page.
            </p>
            {valid.length < 2 ? (
              <button className="primary" onClick={() => action("upload")}>
                <Upload />
                Add another contract
              </button>
            ) : (
              <>
                <div className="choices">
                  {[0, 1].map((i) => (
                    <label key={i}>
                      Contract {i === 0 ? "A" : "B"}
                      <select
                        value={ids[i]}
                        disabled={busy}
                        onChange={(e) => {
                          const next = ids.slice();
                          next[i] = e.target.value;
                          setPair(next);
                          setComparison([]);
                          setChanges(undefined);
                        }}
                      >
                        {valid.map((d) => (
                          <option
                            key={d.id}
                            value={d.id}
                            disabled={d.id === ids[1 - i]}
                          >
                            {d.title} · v{d.version}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => compare()}
                  >
                    {busy ? <LoaderCircle className="spin" /> : <Columns2 />}
                    Compare
                  </button>
                </div>
                <div className="row filters">
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => compare(true)}
                  >
                    Redline A → B
                  </button>
                  <small>Compare wording across the indexed passages</small>
                </div>
                {changes ? (
                  <Redlines
                    rows={changes}
                    open={viewEvidence}
                    docs={pairDocs}
                  />
                ) : comparison.length > 0 ? (
                  <>
                    <label className="row only">
                      <input
                        type="checkbox"
                        checked={different}
                        onChange={(e) => setDifferent(e.target.checked)}
                      />
                      Hide identical passages
                    </label>
                    {comparison
                      .filter((r) => !different || !r.same)
                      .map((r) => (
                        <article key={r.topic}>
                          <h3>
                            {r.topic}{" "}
                            {r.same && <small>Identical wording</small>}
                          </h3>
                          <div className="pair">
                            {r.sources.map((s, i) =>
                              s ? (
                                <Evidence s={s} key={i} open={viewEvidence} />
                              ) : (
                                <div key={i} className="note">
                                  No matching passage found in{" "}
                                  {pairDocs[i]?.title}.
                                </div>
                              ),
                            )}
                          </div>
                        </article>
                      ))}
                    {different && comparison.every((r) => r.same) && (
                      <p>All matched passages are identical.</p>
                    )}
                  </>
                ) : (
                  <div className="empty">
                    <Columns2 />
                    Select two contracts or versions to compare nine topics.
                  </div>
                )}
              </>
            )}
          </section>
        )}
        {page === "Analytics" &&
          (historyState === "ready" ? (
            <Analytics docs={current} history={history} open={(d) => show(d)} />
          ) : (
            <section className="content subpage">
              {historyState === "error" ? (
                <button onClick={() => navigate("Analytics")}>
                  Retry analytics
                </button>
              ) : (
                <p role="status">Loading analytics…</p>
              )}
            </section>
          ))}
        {page === "History" && (
          <section className="content subpage">
            <div className="row spread">
              <h1>Review history</h1>
              {historyState === "ready" && history.length > 0 && (
                <button onClick={() => action("clear")} className="secondary">
                  <Trash2 />
                  Clear history
                </button>
              )}
            </div>
            <p>
              {user.temporary
                ? "This history resets when the server sleeps. Export any answers you want to keep."
                : user.hosted && !user.email
                  ? "Guest history expires after seven days. Create an account to keep your latest 60 reviews."
                  : "Reopen a question and review the sources used at the time."}
            </p>
            {historyState === "loading" ? (
              <div className="empty" role="status">
                <LoaderCircle className="spin" /> Loading saved reviews…
              </div>
            ) : historyState === "error" ? (
              <div className="empty" role="alert">
                Couldn’t load your reviews.
                <button onClick={() => navigate("History")}>Try again</button>
              </div>
            ) : !history.length ? (
              <div className="empty">
                <History />
                Your saved answers will appear here.
                <button onClick={() => navigate("Workspace")}>
                  Ask a question
                </button>
              </div>
            ) : (
              <div className="sheet">
                {history.map((r) => (
                  <button
                    className="history-item"
                    key={r.id}
                    onClick={() =>
                      show(
                        valid.find(
                          (d) => d.id === (r.sources[0]?.doc || r.ids[0]),
                        ),
                        r,
                        r.sources[0],
                      )
                    }
                  >
                    <MessageSquare />
                    <span>
                      <strong>{r.question}</strong>
                      <small>
                        {r.ids.length} contract{r.ids.length > 1 ? "s" : ""} ·{" "}
                        {r.sources.length} source
                        {r.sources.length === 1 ? "" : "s"} · {r.mode}
                      </small>
                    </span>
                    <time>{displayDate(r.created)}</time>
                    <ArrowUpRight />
                  </button>
                ))}
              </div>
            )}
          </section>
        )}
      </main>
      {modal && (
        <Modal title={titles[modal]} close={() => setModal("")}>
          {["upload", "version", "edit"].includes(modal) && (
            <DropForm
              user={user}
              mode={modal}
              doc={target}
              saved={() => {
                setModal("");
                setComparison([]);
                setChanges(undefined);
                navigate("Workspace");
                refresh().catch(report);
              }}
            />
          )}
          {["login", "register"].includes(modal) && (
            <AccountForm
              key={modal}
              signup={modal === "register"}
              hosted={user.hosted}
              forUpload={!!afterSignup.current}
              change={() => setModal(modal === "login" ? "register" : "login")}
              saved={saveUser}
            />
          )}
          {modal === "settings" && (
            <Settings user={user} ai={ai} toggle={setAi} />
          )}
          {modal === "help" && (
            <div className="stack">
              <p>
                {user.hosted
                  ? "Explore six sample agreements as a guest. Sign in to upload PDFs and access your workspace from another device. Guest history expires after seven days."
                  : user.temporary
                    ? "Try the six fictional PDFs or upload a test document. Files and history reset when the server sleeps or restarts."
                    : "Start with six fictional PDFs or upload your own. Guest access depends on this browser session. Create an account to keep access."}
              </p>
              <p>
                <b>Ask</b> searches up to 12 current versions. Choose a single
                version in the search box for a focused review. Click a source
                to open its page.
              </p>
              <p>
                <b>Compare</b> finds matching passages. Different wording can
                have the same meaning. Dates and status use editable metadata,
                with a 60-day expiry window.
              </p>
              <p>
                <b>History</b> keeps the latest 60 results visible. Deleting a
                version removes associated answers.
              </p>
              <a
                href="https://github.com/Himesh94raj/ContractIQ"
                target="_blank"
                rel="noreferrer"
              >
                View source on GitHub
              </a>
              <button className="secondary" onClick={() => action("settings")}>
                <Settings2 />
                Answer settings
              </button>
            </div>
          )}
          {modal === "progress" && progress && (
            <div className="stack">
              <p>{progress.title}</p>
              <p>{progress.error || statusLabel(progress)}</p>
              {progress.retry && (
                <button
                  className="primary"
                  onClick={() => {
                    setModal("");
                    action("retry", progress);
                  }}
                >
                  Retry
                </button>
              )}
            </div>
          )}
          {["delete", "clear"].includes(modal) && (
            <div className="stack">
              <p>
                {modal === "clear"
                  ? "Permanently delete all saved answers? Your contracts will stay in the workspace."
                  : "This permanently removes " +
                    target?.title +
                    " v" +
                    target?.version +
                    ", its indexed passages and associated review history."}
              </p>
              <div className="row justify-end gap-2">
                <button className="secondary" onClick={() => setModal("")}>
                  Cancel
                </button>
                <button className="primary red" onClick={confirm}>
                  {modal === "clear" ? "Clear history" : "Delete version"}
                </button>
              </div>
            </div>
          )}
          {error && <p role="alert">{error}</p>}
        </Modal>
      )}
      {error && !modal && (
        <button className="toast" role="alert" onClick={() => setError("")}>
          {error}
        </button>
      )}
    </>
  );
}
function statusLabel(d: Doc) {
  return d.state === "ready"
    ? "The contract is ready."
    : "Indexing the PDF. You can close this window.";
}
createRoot(document.getElementById("root")!).render(<App />);
