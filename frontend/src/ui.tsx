import {
  useRef,
  useState,
  useEffect,
  type ReactNode,
  type FormEvent,
} from "react";
import {
  X,
  UploadCloud,
  ChevronDown,
  Layers,
  Check,
  ArrowUp,
  LoaderCircle,
  FileText,
  ArrowUpRight,
  ShieldCheck,
  CloudOff,
} from "lucide-react";
import { api, reference, type Source, type Doc, type User } from "./api";

export function FileIcon() {
  return (
    <span className="fileicon">
      <FileText strokeWidth={1.4} />
      <b>PDF</b>
    </span>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="dialog-inside">
        <div className="row spread">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function DropForm({
  user,
  mode,
  doc,
  saved,
}: {
  user: User;
  mode: string;
  doc?: Doc;
  saved: () => void;
}) {
  const [f, setF] = useState<File>(),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState(""),
    [over, setOver] = useState(false);
  const { mb, pages, scans, versions } = user.limits;
  const edit = mode === "edit";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setErr("");
    try {
      if (edit)
        await api("contracts/" + doc!.id, Object.fromEntries(form), "PATCH");
      else {
        if (!f || f.size > mb * 1024 * 1024)
          throw new Error(`Select a PDF up to ${mb} MB.`);
        form.set("file", f);
        if (doc) form.set("previous", doc.id);
        await api("contracts", form);
      }
      saved();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      {edit ? (
        <label>
          Contract name
          <input
            name="title"
            defaultValue={doc?.title}
            required
            maxLength={150}
          />
        </label>
      ) : (
        <>
          {doc && (
            <p>
              A new version of {doc.title} will keep earlier citations
              available.
            </p>
          )}
          {user.hosted && (
            <p>
              Files and reviews are saved to your account. Use non-confidential
              PDFs you have permission to share.
            </p>
          )}
          {user.demo && (
            <p>
              Use fictional documents only.{" "}
              {user.temporary
                ? "Uploads and history reset when the demo server sleeps or restarts."
                : "This demo stores your files and questions on a server. Delete uploads from the document menu when finished."}
            </p>
          )}
          <label
            className={"drop " + (over ? "over" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              setOver(true);
            }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setOver(false);
              setF(e.dataTransfer.files[0]);
            }}
          >
            <input
              type="file"
              aria-label="Choose PDF"
              accept=".pdf,application/pdf"
              onChange={(e) => setF(e.target.files?.[0])}
            />
            {f ? <FileIcon /> : <UploadCloud size={30} />}
            <strong>{f ? f.name : "Choose a PDF or drop it here"}</strong>
            <small>
              {f
                ? (f.size / 1024).toFixed(1) + " KB · Click to change"
                : `${mb} MB · ${pages} pages · up to ${scans} scanned`}
            </small>
          </label>
          {(user.demo || user.hosted) && (
            <small>
              Each workspace holds {versions} versions including samples.
            </small>
          )}
        </>
      )}
      <label>
        Counterparty <em>Optional</em>
        <input
          name="party"
          maxLength={100}
          placeholder="Company or person"
          defaultValue={doc?.party}
        />
      </label>
      <label>
        Expiry date <em>Optional</em>
        <input type="date" name="expiry" defaultValue={doc?.expiry} />
      </label>
      {err && <p role="alert">{err}</p>}
      <button disabled={busy || (!edit && !f)} className="primary full">
        {busy ? (
          <LoaderCircle className="spin" />
        ) : edit ? (
          "Save changes"
        ) : (
          "Upload PDF"
        )}
      </button>
    </form>
  );
}
export function AccountForm({
  hosted,
  forUpload,
  signup,
  change,
  saved,
}: {
  hosted: boolean;
  forUpload: boolean;
  signup: boolean;
  change: () => void;
  saved: (u: User) => void;
}) {
  const [err, setErr] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      saved(
        await api<User>(
          "auth/" + (signup ? "register" : "login"),
          Object.fromEntries(new FormData(e.currentTarget)),
        ),
      );
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      <p>
        {hosted
          ? signup
            ? forUpload
              ? "Create an account to upload a PDF and keep your reviews across devices."
              : "Keep your workspace across devices. Use a unique password. Password recovery is unavailable."
            : "Sign in to open your saved files and history. This replaces the guest workspace."
          : signup
            ? "Keep your current workspace and sign in from another device."
            : "Signing in replaces this guest session. Create an account first to keep guest uploads."}
      </p>
      {signup && (
        <label>
          Name
          <input name="name" autoComplete="name" required maxLength={60} />
        </label>
      )}
      <label>
        Email
        <input name="email" type="email" required autoComplete="email" />
      </label>
      <label>
        Password
        <input
          name="password"
          type="password"
          placeholder="At least 10 characters"
          autoComplete={signup ? "new-password" : "current-password"}
          minLength={10}
          maxLength={128}
          required
        />
      </label>
      {err && <p role="alert">{err}</p>}
      <button disabled={busy} className="primary full">
        {signup ? "Create account" : "Sign in"}
      </button>
      <button type="button" className="text-button" onClick={change}>
        {signup ? "Already registered? Sign in" : "Create an account instead"}
      </button>
    </form>
  );
}
export function Composer({
  docs,
  scope,
  setScope,
  ask,
  busy,
  compact = false,
}: {
  docs: Doc[];
  scope?: string;
  setScope?: (s: string) => void;
  ask: (q: string) => void;
  busy: boolean;
  compact?: boolean;
}) {
  const [q, setQ] = useState("");
  const current = docs.find((d) => d.id === scope);
  const input = useRef<HTMLInputElement>(null);
  function send() {
    if (!q.trim()) {
      input.current?.focus();
      return;
    }
    ask(q.trim());
    setQ("");
  }
  return (
    <form
      className={"composer" + (compact ? " compact" : "")}
      onSubmit={(e) => {
        e.preventDefault();
        send();
      }}
    >
      {setScope && (
        <div className="scope">
          <Layers />
          <span>{current?.title || "All contracts"}</span>
          <ChevronDown size={15} />
          <select
            aria-label="Search scope"
            value={scope}
            onChange={(e) => setScope(e.target.value)}
          >
            <option value="">All contracts</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title} · v{d.version}
              </option>
            ))}
          </select>
        </div>
      )}
      <input
        ref={input}
        maxLength={900}
        aria-label="Question"
        value={q}
        placeholder={
          compact
            ? "Ask a question or follow-up…"
            : "Ask a question about your contracts…"
        }
        onChange={(e) => setQ(e.target.value)}
      />
      <button
        className="send"
        type="submit"
        disabled={busy || !docs.length}
        aria-label="Ask question"
      >
        {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
      </button>
    </form>
  );
}
export function Evidence({
  s,
  open,
  active,
}: {
  s: Source;
  open: (s: Source) => void;
  active?: boolean;
}) {
  return (
    <button
      className={"evidence " + (active ? "selected" : "")}
      onClick={() => open(s)}
    >
      <div className="row spread">
        <strong>{s.heading || s.title}</strong>
        <ArrowUpRight size={16} />
      </div>
      {s.claim && <p className="claim">{s.claim}</p>}
      <p>{s.quote}</p>
      <small>
        {s.title} · v{s.version} · {reference(s)}
      </small>
    </button>
  );
}
export function Settings({
  user,
  ai,
  toggle,
}: {
  user: User;
  ai: boolean;
  toggle: (b: boolean) => void;
}) {
  return (
    <div className="stack">
      <div className="setting">
        <CloudOff />
        <div>
          <strong>Original passages</strong>
          <p>
            Questions return matching clauses and page links. Search uses{" "}
            {user.encoder === "offline"
              ? "local term vectors"
              : "local MiniLM embeddings"}
            .
          </p>
        </div>
        {!ai && <Check />}
      </div>
      {user.ai && (
        <>
          <div className="setting">
            <ShieldCheck />
            <div>
              <strong>Optional AI answers</strong>
              <p>
                {user.ai
                  ? "When enabled, your question, document titles and retrieved text go to OpenAI for synthesis. Use only approved documents."
                  : "The server has no API key configured. You can still search, compare and review source text."}
              </p>
            </div>
          </div>
          <label className="row">
            <input
              type="checkbox"
              disabled={!user.ai}
              checked={ai}
              onChange={(e) => toggle(e.target.checked)}
            />{" "}
            Send retrieved passages to OpenAI
          </label>
        </>
      )}
      <p className="muted">
        Use these tools to review language in context. Verify important terms
        against the original PDF.
      </p>
    </div>
  );
}
