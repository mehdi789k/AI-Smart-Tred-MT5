import { useEffect, useRef, useState } from "react";
import { EmptyState } from "./ui";
import { useI18n } from "../i18n";

export type Candle = {
  time: string | null;
  open: number;
  high: number;
  low: number;
  close: number;
};

export type EquityPoint = {
  time: string | null;
  equity: number;
};

function sma(values: number[], period: number): (number | null)[] {
  const out: (number | null)[] = [];
  let sum = 0;
  for (let i = 0; i < values.length; i += 1) {
    sum += values[i];
    if (i >= period) sum -= values[i - period];
    out.push(i >= period - 1 ? sum / period : null);
  }
  return out;
}

function formatChartTime(value: string | null): string {
  if (!value) return "";
  return value.slice(0, 16).replace("T", " ");
}

function niceStep(range: number, targetTicks: number): number {
  if (range <= 0) return 1;
  const raw = range / Math.max(1, targetTicks);
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  for (const factor of [1, 2, 2.5, 5, 10]) {
    if (raw <= factor * magnitude) return factor * magnitude;
  }
  return 10 * magnitude;
}

export function CandleChart({
  bars,
  showSma = true,
}: {
  bars: Candle[];
  showSma?: boolean;
}) {
  const { tx } = useI18n();
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<number | null>(null);

  if (bars.length === 0) {
    return <EmptyState title={tx("دادهی کندل برای این نماد نیست", "No candle data for this symbol")} />;
  }
  const width = 600;
  const height = 220;
  const padding = 8;
  const lows = bars.map((bar) => bar.low);
  const highs = bars.map((bar) => bar.high);
  const min = Math.min(...lows);
  const max = Math.max(...highs);
  const range = max - min || 1;
  const step = width / bars.length;
  const x = (index: number) => padding + index * step + step / 2;
  const y = (price: number) =>
    padding + (1 - (price - min) / range) * (height - 2 * padding);

  const closes = bars.map((bar) => bar.close);
  const fast = sma(closes, Math.min(9, Math.max(2, Math.floor(bars.length / 4))));
  const slow = sma(closes, Math.min(21, Math.max(3, Math.floor(bars.length / 2))));
  const linePath = (values: (number | null)[]) => {
    let d = "";
    let pen = false;
    values.forEach((value, index) => {
      if (value === null) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(index).toFixed(1)},${y(value).toFixed(1)} `;
      pen = true;
    });
    return d.trim();
  };

  const hoveredIndex =
    hover === null || hover < 0 || hover >= bars.length ? null : hover;
  const hoveredBar = hoveredIndex === null ? null : bars[hoveredIndex];

  const handleMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0) return;
    const ratio = (event.clientX - rect.left) / rect.width;
    const localX = ratio * width;
    const index = Math.floor((localX - padding) / step);
    setHover(Math.max(0, Math.min(bars.length - 1, index)));
  };

  return (
    <div className="relative">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={tx("نمودار کندل", "Candlestick chart")}
        data-testid="candle-chart"
        className="h-56 w-full cursor-crosshair"
        onMouseMove={handleMove}
        onMouseLeave={() => setHover(null)}
      >
        {[0.25, 0.5, 0.75].map((fraction) => (
          <line
            key={fraction}
            x1={padding}
            x2={width - padding}
            y1={padding + fraction * (height - 2 * padding)}
            y2={padding + fraction * (height - 2 * padding)}
            stroke="#1e293b"
            strokeWidth={1}
          />
        ))}
        {bars.map((bar, index) => {
          const color = bar.close >= bar.open ? "#34d399" : "#f87171";
          return (
            <g key={`${bar.time ?? index}-${index}`}>
              <line
                x1={x(index)}
                y1={y(bar.high)}
                x2={x(index)}
                y2={y(bar.low)}
                stroke={color}
                strokeWidth={1}
              />
              <rect
                x={x(index) - Math.max(1, step * 0.2)}
                y={Math.min(y(bar.open), y(bar.close))}
                width={Math.max(2, step * 0.4)}
                height={Math.max(1, Math.abs(y(bar.open) - y(bar.close)))}
                fill={color}
              />
            </g>
          );
        })}
        {showSma && fast.some((value) => value !== null) ? (
          <path d={linePath(fast)} fill="none" stroke="#38bdf8" strokeWidth={1.2} opacity={0.9} />
        ) : null}
        {showSma && slow.some((value) => value !== null) ? (
          <path d={linePath(slow)} fill="none" stroke="#fbbf24" strokeWidth={1.2} opacity={0.9} />
        ) : null}
        {hoveredIndex !== null ? (
          <line
            x1={x(hoveredIndex)}
            x2={x(hoveredIndex)}
            y1={padding}
            y2={height - padding}
            stroke="#64748b"
            strokeWidth={1}
            strokeDasharray="3 3"
          />
        ) : null}
      </svg>
      {hoveredBar ? (
        <div
          dir="ltr"
          className="pointer-events-none absolute top-1 rounded-md border border-slate-700 bg-slate-950/90 px-2 py-1 text-[11px] tabular-nums text-slate-200"
        >
          <span className="text-slate-400">{formatChartTime(hoveredBar.time)}</span>{" "}
          O {hoveredBar.open} H {hoveredBar.high} L {hoveredBar.low} C{" "}
          <span className={hoveredBar.close >= hoveredBar.open ? "text-emerald-300" : "text-rose-300"}>
            {hoveredBar.close}
          </span>
        </div>
      ) : null}
      {showSma ? (
        <div className="mt-1 flex items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-sky-400" /> {tx("میانگین سریع", "Fast SMA")}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-amber-400" /> {tx("آهسته", "Slow")}
          </span>
        </div>
      ) : null}
    </div>
  );
}

export function EquityCurve({ points }: { points: EquityPoint[] }) {
  const { tx } = useI18n();
  if (points.length === 0) {
    return <EmptyState title={tx("منحنی سود و زیان خالی است", "Equity curve is empty")} />;
  }
  const width = 600;
  const height = 220;
  const padding = 8;
  const values = points.map((point) => point.equity);
  const min = Math.min(0, ...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const x = (index: number) =>
    padding +
    (points.length === 1
      ? width / 2
      : (index / (points.length - 1)) * (width - 2 * padding));
  const y = (value: number) =>
    padding + (1 - (value - min) / range) * (height - 2 * padding);

  let peak = -Infinity;
  let maxDrawdown = 0;
  for (const value of values) {
    if (value > peak) peak = value;
    const dd = peak - value;
    if (dd > maxDrawdown) maxDrawdown = dd;
  }
  const last = values[values.length - 1];
  const netChange = last - values[0];

  const step = niceStep(range, 4);
  const gridLines: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) {
    gridLines.push(v);
  }

  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const handleMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const svg = svgRef.current;
    if (!svg || points.length < 2) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0) return;
    const ratio = (event.clientX - rect.left) / rect.width;
    const localX = ratio * width;
    const fraction = (localX - padding) / (width - 2 * padding);
    const index = Math.round(fraction * (points.length - 1));
    setHover(Math.max(0, Math.min(points.length - 1, index)));
  };
  const hoveredPoint = hover === null ? null : points[hover];

  const baselineY = y(0);
  const areaPath =
    `M${x(0).toFixed(1)},${baselineY.toFixed(1)} ` +
    points.map((point, index) => `L${x(index).toFixed(1)},${y(point.equity).toFixed(1)}`).join(" ") +
    ` L${x(points.length - 1).toFixed(1)},${baselineY.toFixed(1)} Z`;

  return (
    <div className="relative">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={tx("منحنی سود و زیان", "Equity curve")}
        data-testid="equity-chart"
        className="h-56 w-full cursor-crosshair"
        onMouseMove={handleMove}
        onMouseLeave={() => setHover(null)}
      >
        {gridLines.map((value) => (
          <g key={value}>
            <line
              x1={padding}
              x2={width - padding}
              y1={y(value)}
              y2={y(value)}
              stroke="#1e293b"
              strokeWidth={1}
            />
            <text
              x={width - padding}
              y={y(value) - 2}
              textAnchor="end"
              fontSize={9}
              fill="#64748b"
            >
              {value.toFixed(Math.abs(value) >= 100 ? 0 : 2)}
            </text>
          </g>
        ))}
        <path d={areaPath} fill="#38bdf8" opacity={0.08} />
        {values.some((value) => value < 0) ? (
          <line
            x1={padding}
            x2={width - padding}
            y1={baselineY}
            y2={baselineY}
            stroke="#475569"
            strokeWidth={1}
            strokeDasharray="4 3"
          />
        ) : null}
        <polyline
          points={points
            .map((point, index) => `${x(index)},${y(point.equity)}`)
            .join(" ")}
          fill="none"
          stroke="#38bdf8"
          strokeWidth={2}
        />
        {hover !== null ? (
          <g>
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={padding}
              y2={height - padding}
              stroke="#64748b"
              strokeWidth={1}
              strokeDasharray="3 3"
            />
            <circle cx={x(hover)} cy={y(hoveredPoint!.equity)} r={3} fill="#38bdf8" />
          </g>
        ) : null}
      </svg>
      {hoveredPoint ? (
        <div
          dir="ltr"
          className="pointer-events-none absolute top-1 rounded-md border border-slate-700 bg-slate-950/90 px-2 py-1 text-[11px] tabular-nums text-slate-200"
        >
          <span className="text-slate-400">{formatChartTime(hoveredPoint.time)}</span>{" "}
          <span className={hoveredPoint.equity >= 0 ? "text-emerald-300" : "text-rose-300"}>
            {hoveredPoint.equity.toFixed(2)}
          </span>
        </div>
      ) : null}
      <div className="mt-1 flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
        <span>
          {tx("تغییر خالص", "Net change")}:{" "}
          <span className={netChange >= 0 ? "text-emerald-300" : "text-rose-300"}>
            {netChange >= 0 ? "+" : ""}
            {netChange.toFixed(2)}
          </span>
        </span>
        <span>
          {tx("بیشترین افت", "Max drawdown")}: {maxDrawdown.toFixed(2)}
        </span>
        <span>
          {tx("نقطه‌ها", "Points")}: {points.length}
        </span>
      </div>
    </div>
  );
}
export function Sparkline({
  values,
  tone = "info",
}: {
  values: number[];
  tone?: "positive" | "negative" | "info";
}) {
  if (values.length < 2) {
    return <span className="text-xs text-slate-500">—</span>;
  }
  const width = 120;
  const height = 32;
  const padding = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const x = (index: number) =>
    padding + (index / (values.length - 1)) * (width - 2 * padding);
  const y = (value: number) =>
    padding + (1 - (value - min) / range) * (height - 2 * padding);
  const stroke =
    tone === "positive" ? "#34d399" : tone === "negative" ? "#f87171" : "#38bdf8";
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="sparkline"
      data-testid="sparkline"
      className="h-8 w-full max-w-[120px]"
    >
      <polyline
        points={values.map((value, index) => `${x(index)},${y(value)}`).join(" ")}
        fill="none"
        stroke={stroke}
        strokeWidth={1.5}
      />
    </svg>
  );
}
