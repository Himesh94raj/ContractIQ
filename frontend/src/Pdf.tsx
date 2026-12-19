import { useEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  ZoomIn,
  ZoomOut,
  LoaderCircle,
} from "lucide-react";
import {
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentProxy,
} from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { filePath, type Doc, type Source } from "./api";
GlobalWorkerOptions.workerSrc = worker;
export default function Pdf({ doc, source }: { doc: Doc; source?: Source }) {
  const [pdf, setPdf] = useState<PDFDocumentProxy>(),
    [page, setPage] = useState(source?.page || 1),
    [zoom, setZoom] = useState(1),
    [error, setError] = useState(false),
    [loaded, setLoaded] = useState(false);
  const canvas = useRef<HTMLCanvasElement>(null),
    pane = useRef<HTMLDivElement>(null),
    marker = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const task = getDocument({ url: filePath(doc.id), useSystemFonts: true });
    let active = true;
    task.promise
      .then((p) => active && setPdf(p))
      .catch(() => active && setError(true));
    return () => {
      active = false;
      void task.destroy();
    };
  }, [doc.id]);
  useEffect(() => {
    if (source) setPage(source.page);
  }, [source]);
  useEffect(() => {
    if (!pdf) return;
    let active = true;
    let cancel: (() => void) | undefined;
    setLoaded(false);
    pdf
      .getPage(page)
      .then((p) => {
        if (!active) return;
        const c = canvas.current!,
          v = p.getViewport({
            scale: Math.min(
              3,
              1900 / p.getViewport({ scale: 1 }).width,
              2500 / p.getViewport({ scale: 1 }).height,
            ),
          });
        c.width = v.width;
        c.height = v.height;
        const render = p.render({ canvas: c, viewport: v });
        cancel = () => render.cancel();
        return render.promise.then(() => {
          if (active) setLoaded(true);
        });
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
      cancel?.();
    };
  }, [pdf, page]);
  useEffect(() => {
    if (loaded && pane.current) {
      const el = pane.current,
        rect = marker.current?.getBoundingClientRect();
      el.scrollTo({
        top: rect
          ? rect.top -
            el.getBoundingClientRect().top +
            el.scrollTop -
            el.clientHeight * 0.3
          : 0,
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
    }
  }, [source, loaded, page, zoom]);
  const b = source?.page === page ? source.box : null;
  return (
    <div className="reader">
      <div className="pdf-bar">
        <button
          aria-label="Previous page"
          disabled={page === 1}
          onClick={() => setPage(page - 1)}
        >
          <ChevronLeft />
        </button>
        <span>
          {page} / {doc.pages}
        </span>
        <button
          aria-label="Next page"
          disabled={page === doc.pages}
          onClick={() => setPage(page + 1)}
        >
          <ChevronRight />
        </button>
        <i />
        <button
          aria-label="Zoom out"
          disabled={zoom <= 0.75}
          onClick={() => setZoom(zoom - 0.25)}
        >
          <ZoomOut />
        </button>
        <span>{zoom * 100}%</span>
        <button
          aria-label="Zoom in"
          disabled={zoom >= 2}
          onClick={() => setZoom(zoom + 0.25)}
        >
          <ZoomIn />
        </button>
        <a
          title="Download PDF"
          aria-label="Download PDF"
          href={filePath(doc.id)}
          download={doc.title + ".pdf"}
        >
          <Download />
        </a>
      </div>
      <div className="paper-pane" ref={pane}>
        {error ? (
          <p>Preview unavailable. Download the file to view it.</p>
        ) : (
          <>
            {!loaded && <LoaderCircle className="spin" />}
            <div
              className="paper"
              style={{ width: zoom * 100 + "%", opacity: loaded ? 1 : 0 }}
            >
              <canvas ref={canvas} />
              {b && (
                <div
                  className="marker"
                  ref={marker}
                  key={source?.id}
                  style={{
                    left: b[0] * 100 + "%",
                    top: b[1] * 100 + "%",
                    width: (b[2] - b[0]) * 100 + "%",
                    height: (b[3] - b[1]) * 100 + "%",
                  }}
                />
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
