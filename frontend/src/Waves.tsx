import { useEffect, useRef } from "react";

// Render translucent folded ribbons at display resolution. Animation is compositor-only.
export function Waves() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!,
      ctx = canvas.getContext("2d")!;
    function draw() {
      const w = (canvas.width = Math.min(3400, canvas.offsetWidth * 2)),
        h = (canvas.height = canvas.offsetHeight * 2);
      ctx.setTransform(w / 1440, 0, 0, h / 330, 0, 0);
      const halo = (x: number, y: number, r: number, c: string) => {
        const g = ctx.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, c);
        g.addColorStop(1, "#ffffff00");
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, 1440, 330);
      };
      ctx.fillStyle = "#eef1ff";
      ctx.fillRect(0, 0, 1440, 330);
      halo(65, 140, 650, "#bedcfc");
      halo(1340, 44, 710, "#e9d4ff");
      halo(760, 120, 520, "#fff");
      const ribbon = (right: boolean, layer: number, colors: string[]) => {
        ctx.save();
        if (right) {
          ctx.translate(1440, 0);
          ctx.scale(-1, 1);
        }
        for (let i = 0; i < 265; i++) {
          const t = i / 264;
          const g = ctx.createLinearGradient(20, 0, 840, 0);
          const col = colors[Math.floor(t * (colors.length - 1))],
            next =
              colors[
                Math.min(
                  colors.length - 1,
                  Math.floor(t * (colors.length - 1)) + 1,
                )
              ];
          const mix = (t * (colors.length - 1)) % 1;
          const rgb = [1, 3, 5].map((k) =>
            Math.round(
              parseInt(col.slice(k, k + 2), 16) * (1 - mix) +
                parseInt(next.slice(k, k + 2), 16) * mix,
            ),
          );
          const ink = "rgba(" + rgb.join(",");
          g.addColorStop(0, ink + ",.83)");
          g.addColorStop(0.26, ink + ",.63)");
          g.addColorStop(0.64, ink + ",.15)");
          g.addColorStop(1, ink + ",0)");
          ctx.beginPath();
          if (layer === 0) {
            ctx.moveTo(-10, 38 + t * 220);
            ctx.bezierCurveTo(
              200,
              25 + 290 * t,
              230 + 120 * t,
              348 - 130 * t,
              540 + 180 * t,
              285 + t * 45,
            );
            ctx.bezierCurveTo(710, 275, 865, 360, 970, 340);
          } else if (layer === 1) {
            ctx.moveTo(-12, 120 + t * 202);
            ctx.bezierCurveTo(
              180,
              24 + t * 315,
              225 + 130 * t,
              402 - 210 * t,
              495 + 85 * t,
              307 + 120 * t,
            );
            ctx.lineTo(800, 380);
          } else {
            ctx.moveTo(-10, 266 - t * 88);
            ctx.bezierCurveTo(
              142 + 44 * t,
              175 - 74 * t,
              225,
              388 - 65 * t,
              558,
              342 - t * 40,
            );
            ctx.quadraticCurveTo(760, 298, 850, 335);
          }
          ctx.strokeStyle = g;
          ctx.lineWidth = i % 8 === 0 ? 0.5 : 1.32;
          ctx.stroke();
          if (i % 7 === 0) {
            ctx.strokeStyle = "rgba(255,255,255,.42)";
            ctx.lineWidth = 0.52;
            ctx.stroke();
          }
        }
        ctx.restore();
      };
      ribbon(false, 0, ["#e5f4ff", "#b4d9ff", "#6b9cf9", "#8195fa", "#b0ccff"]);
      ribbon(false, 1, ["#fbffff", "#6cccf6", "#80a0ff", "#9996f8", "#d6d6ff"]);
      ribbon(false, 2, ["#c5caff", "#6c82e8", "#96bafa", "#ffffff"]);
      ctx.save();
      ctx.translate(0, -34);
      ribbon(true, 0, ["#f8e7ff", "#e5bafb", "#b0a1ff", "#9b91fb", "#d6d6ff"]);
      ctx.restore();
      ribbon(true, 1, ["#fff7ff", "#c49afa", "#8b77ee", "#8193ff", "#d4dfff"]);
      ribbon(true, 2, ["#bfb2ff", "#a491fa", "#c4b8fc", "#f5f2ff"]);
      halo(725, 292, 455, "#f8f9ff");
    }
    const resize = new ResizeObserver(draw);
    resize.observe(canvas);
    return () => resize.disconnect();
  }, []);
  return <canvas ref={ref} className="waves" aria-hidden />;
}
