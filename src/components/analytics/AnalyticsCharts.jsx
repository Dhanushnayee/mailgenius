import { cn } from '@/utils/cn';

const PALETTE = [
  'var(--color-primary)',
  '#0ea5e9',
  '#10b981',
  '#f59e0b',
  '#8b5cf6',
  '#ef4444',
];

/**
 * Pure-React responsive SVG line/area chart for daily activity series.
 * Handles empty/all-zero datasets cleanly without NaN coordinates.
 */
export function ActivityLineChart({
  data = [],
  series = [
    { key: 'ai_requests', label: 'AI Requests', color: 'var(--color-primary)' },
    { key: 'emails_sent', label: 'Sent via Gmail', color: '#10b981' },
    { key: 'emails_generated', label: 'Generated', color: '#0ea5e9' },
  ],
  height = 200,
  ariaLabel = 'Activity over time chart',
}) {
  if (!Array.isArray(data) || data.length === 0) {
    return (
      <div className="flex h-44 items-center justify-center rounded-[var(--radius-md)] border border-dashed border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs text-[var(--color-text-muted)]">
        No activity recorded for this reporting period.
      </div>
    );
  }

  const width = 640;
  const padLeft = 36;
  const padRight = 16;
  const padTop = 14;
  const padBottom = 28;
  const innerW = width - padLeft - padRight;
  const innerH = height - padTop - padBottom;

  let maxVal = 0;
  for (const row of data) {
    for (const s of series) {
      const val = Number(row?.[s.key] || 0);
      if (val > maxVal) maxVal = val;
    }
  }
  const yMax = Math.max(1, maxVal);
  const stepX = data.length > 1 ? innerW / (data.length - 1) : 0;

  const toX = (idx) => (data.length === 1 ? padLeft + innerW / 2 : padLeft + idx * stepX);
  const toY = (val) => padTop + innerH - (Math.max(0, Number(val || 0)) / yMax) * innerH;

  const labelStep = Math.max(1, Math.ceil(data.length / 6));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-4 text-xs">
        {series.map((s, idx) => (
          <div key={s.key} className="inline-flex items-center gap-1.5 text-[var(--color-text-secondary)]">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: s.color || PALETTE[idx % PALETTE.length] }}
              aria-hidden="true"
            />
            <span>{s.label}</span>
          </div>
        ))}
      </div>
      <div className="w-full overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={ariaLabel}
          className="h-auto w-full min-w-[360px]"
        >
          {[0, 0.5, 1].map((tick) => {
            const y = padTop + innerH - tick * innerH;
            const labelVal = Math.round(tick * yMax);
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke="var(--color-border)"
                  strokeDasharray="3 3"
                  strokeWidth="1"
                />
                <text
                  x={padLeft - 6}
                  y={y + 3}
                  textAnchor="end"
                  fontSize="10"
                  fill="var(--color-text-muted)"
                >
                  {labelVal}
                </text>
              </g>
            );
          })}

          {series.map((s, sIdx) => {
            const color = s.color || PALETTE[sIdx % PALETTE.length];
            const points = data.map((row, idx) => `${toX(idx)},${toY(row?.[s.key])}`).join(' ');
            return (
              <g key={s.key}>
                {data.length > 1 && (
                  <polyline
                    fill="none"
                    stroke={color}
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    points={points}
                  />
                )}
                {data.map((row, idx) => {
                  const val = Number(row?.[s.key] || 0);
                  if (data.length > 35 && val === 0) return null;
                  return (
                    <circle
                      key={`${s.key}-${row.date || idx}`}
                      cx={toX(idx)}
                      cy={toY(val)}
                      r={data.length > 35 ? 2 : 3}
                      fill={color}
                    >
                      <title>{`${row.date}: ${s.label} = ${val}`}</title>
                    </circle>
                  );
                })}
              </g>
            );
          })}

          {data.map((row, idx) => {
            if (idx % labelStep !== 0 && idx !== data.length - 1) return null;
            const shortLabel = typeof row.date === 'string' ? row.date.slice(5) : String(idx + 1);
            return (
              <text
                key={`x-${row.date || idx}`}
                x={toX(idx)}
                y={height - 6}
                textAnchor="middle"
                fontSize="10"
                fill="var(--color-text-muted)"
              >
                {shortLabel}
              </text>
            );
          })}
        </svg>
      </div>
    </div>
  );
}

/**
 * Horizontal bar chart for feature or category distribution.
 */
export function FeatureBarChart({
  items = [],
  emptyText = 'No usage recorded in this period.',
  valueLabel = 'requests',
}) {
  if (!Array.isArray(items) || items.length === 0) {
    return (
      <div className="flex h-32 items-center justify-center rounded-[var(--radius-md)] border border-dashed border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs text-[var(--color-text-muted)]">
        {emptyText}
      </div>
    );
  }

  const maxVal = Math.max(1, ...items.map((item) => Number(item.value ?? item.count ?? 0)));

  return (
    <div className="space-y-3" role="list">
      {items.map((item, idx) => {
        const val = Number(item.value ?? item.count ?? 0);
        const pct = Math.round((val / maxVal) * 100);
        const color = item.color || PALETTE[idx % PALETTE.length];
        return (
          <div key={item.key || item.label || idx} role="listitem" className="space-y-1">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="truncate font-medium text-[var(--color-text-primary)]">
                {item.label}
              </span>
              <span className="shrink-0 tabular-nums text-[var(--color-text-secondary)]">
                {val.toLocaleString()} {valueLabel}
                {item.sublabel ? ` · ${item.sublabel}` : ''}
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--color-surface-subtle)]">
              <div
                className="h-full rounded-full transition-all"
                style={{
                  width: `${val > 0 ? Math.max(4, pct) : 0}%`,
                  backgroundColor: color,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Compact SVG ring/donut chart for status breakdown (e.g., sent vs failed vs scheduled).
 */
export function StatusDonutChart({
  segments = [],
  centerLabel = 'Total',
  emptyText = 'No records in this period.',
}) {
  const validSegments = (segments || []).filter((s) => Number(s.value || 0) > 0);
  const total = validSegments.reduce((acc, s) => acc + Number(s.value || 0), 0);

  if (total === 0) {
    return (
      <div className="flex h-36 items-center justify-center rounded-[var(--radius-md)] border border-dashed border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs text-[var(--color-text-muted)]">
        {emptyText}
      </div>
    );
  }

  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row">
      <svg
        viewBox="0 0 120 120"
        className="h-28 w-28 shrink-0"
        role="img"
        aria-label={`${centerLabel}: ${total}`}
      >
        <circle
          cx="60"
          cy="60"
          r={radius}
          fill="none"
          stroke="var(--color-surface-subtle)"
          strokeWidth="14"
        />
        {validSegments.map((seg, idx) => {
          const val = Number(seg.value || 0);
          const dash = (val / total) * circumference;
          const strokeDashoffset = -offset;
          offset += dash;
          return (
            <circle
              key={seg.key || seg.label || idx}
              cx="60"
              cy="60"
              r={radius}
              fill="none"
              stroke={seg.color || PALETTE[idx % PALETTE.length]}
              strokeWidth="14"
              strokeDasharray={`${dash} ${circumference}`}
              strokeDashoffset={strokeDashoffset}
              transform="rotate(-90 60 60)"
            >
              <title>{`${seg.label}: ${val}`}</title>
            </circle>
          );
        })}
        <text
          x="60"
          y="57"
          textAnchor="middle"
          fontSize="16"
          fontWeight="600"
          fill="var(--color-text-primary)"
        >
          {total.toLocaleString()}
        </text>
        <text
          x="60"
          y="71"
          textAnchor="middle"
          fontSize="9"
          fill="var(--color-text-muted)"
        >
          {centerLabel}
        </text>
      </svg>

      <div className="w-full space-y-2">
        {segments.map((seg, idx) => {
          const val = Number(seg.value || 0);
          const pct = total > 0 ? Math.round((val / total) * 100) : 0;
          return (
            <div key={seg.key || seg.label || idx} className="flex items-center justify-between gap-2 text-xs">
              <div className="inline-flex items-center gap-2">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: seg.color || PALETTE[idx % PALETTE.length] }}
                  aria-hidden="true"
                />
                <span className="text-[var(--color-text-secondary)]">{seg.label}</span>
              </div>
              <span className="font-medium tabular-nums text-[var(--color-text-primary)]">
                {val.toLocaleString()} ({pct}%)
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Quota progress bar showing used vs limit with warning/danger color thresholds.
 */
export function QuotaProgressBar({ label, used = 0, limit = 0, unit = '' }) {
  const safeUsed = Math.max(0, Number(used || 0));
  const safeLimit = Math.max(0, Number(limit || 0));
  const unlimited = safeLimit === 0;
  const pct = unlimited ? 0 : Math.min(100, Math.round((safeUsed / safeLimit) * 100));
  const barTone =
    pct >= 95
      ? 'bg-[var(--color-danger)]'
      : pct >= 80
        ? 'bg-amber-500'
        : 'bg-[var(--color-primary)]';

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-[var(--color-text-primary)]">{label}</span>
        <span className="tabular-nums text-[var(--color-text-secondary)]">
          {safeUsed.toLocaleString()}
          {unlimited ? ' used' : ` / ${safeLimit.toLocaleString()}`}
          {unit ? ` ${unit}` : ''}
          {!unlimited ? ` (${pct}%)` : ''}
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuenow={unlimited ? 0 : pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-2 w-full overflow-hidden rounded-full bg-[var(--color-surface-subtle)]"
      >
        <div
          className={cn('h-full rounded-full transition-all', barTone)}
          style={{ width: `${unlimited ? 0 : Math.max(safeUsed > 0 ? 3 : 0, pct)}%` }}
        />
      </div>
    </div>
  );
}
