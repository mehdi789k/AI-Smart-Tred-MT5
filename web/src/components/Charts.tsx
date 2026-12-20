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

export function CandleChart({ bars }: { bars: Candle[] }) {
  const { tx } = useI18n();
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

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={tx("نمودار کندل", "Candlestick chart")}
      data-testid="candle-chart"
      className="h-56 w-full"
    >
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
    </svg>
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

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={tx("منحنی سود و زیان", "Equity curve")}
      data-testid="equity-chart"
      className="h-56 w-full"
    >
      <polyline
        points={points
          .map((point, index) => `${x(index)},${y(point.equity)}`)
          .join(" ")}
        fill="none"
        stroke="#38bdf8"
        strokeWidth={2}
      />
    </svg>
  );
}