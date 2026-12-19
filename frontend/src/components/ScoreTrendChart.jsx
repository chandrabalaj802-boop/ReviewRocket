import React from 'react';

/**
 * Responsive SVG line chart showing PR review score over time (0–100).
 * Styled to match the deep maroon & light pink aesthetic with zero paid libraries.
 */
export default function ScoreTrendChart({ data = [] }) {
  if (!data.length) {
    return (
      <div className="state-panel" style={{ padding: '2rem 1rem' }}>
        <p style={{ margin: 0 }}>
          No completed reviews yet. Connect a repository and open a pull request to chart score trends.
        </p>
      </div>
    );
  }

  const width = 760;
  const height = 240;
  const padLeft = 44;
  const padRight = 24;
  const padTop = 22;
  const padBottom = 38;
  const innerW = width - padLeft - padRight;
  const innerH = height - padTop - padBottom;

  const yTicks = [0, 25, 50, 75, 100];
  const points = data.map((point, idx) => {
    const x =
      data.length === 1
        ? padLeft + innerW / 2
        : padLeft + (idx / (data.length - 1)) * innerW;
    const clampedScore = Math.max(0, Math.min(100, Number(point.score ?? 0)));
    const y = padTop + innerH - (clampedScore / 100) * innerH;
    return { ...point, x, y, score: clampedScore };
  });

  const linePath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(' ');

  const areaPath =
    points.length > 1
      ? `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${(padTop + innerH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(padTop + innerH).toFixed(1)} Z`
      : '';

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="chart-svg"
      role="img"
      aria-label="Review score trend over time"
    >
      <defs>
        <linearGradient id="scoreAreaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#E3C0DD" stopOpacity="0.34" />
          <stop offset="100%" stopColor="#E3C0DD" stopOpacity="0.02" />
        </linearGradient>
      </defs>

      {/* Horizontal grid lines */}
      {yTicks.map((tick) => {
        const y = padTop + innerH - (tick / 100) * innerH;
        return (
          <g key={tick}>
            <line
              x1={padLeft}
              y1={y}
              x2={width - padRight}
              y2={y}
              stroke="rgba(227, 192, 221, 0.22)"
              strokeDasharray={tick === 0 ? undefined : '4 5'}
            />
            <text
              x={padLeft - 10}
              y={y + 4}
              textAnchor="end"
              fill="#E3C0DD"
              fontSize="11"
              fontFamily="Source Serif 4, Georgia, serif"
            >
              {tick}
            </text>
          </g>
        );
      })}

      {/* Shaded area under curve */}
      {areaPath && <path d={areaPath} fill="url(#scoreAreaGrad)" />}

      {/* Line */}
      {points.length > 1 && (
        <path
          d={linePath}
          fill="none"
          stroke="#E3C0DD"
          strokeWidth="2.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      )}

      {/* Data points and x labels */}
      {points.map((p, idx) => {
        const showLabel =
          data.length <= 10 || idx === 0 || idx === data.length - 1 || idx % 2 === 0;
        return (
          <g key={p.id ?? idx}>
            <circle
              cx={p.x}
              cy={p.y}
              r="5.5"
              fill="#570506"
              stroke="#E3C0DD"
              strokeWidth="2.4"
            >
              <title>{`${p.repo_name} ${p.label} — ${p.score}/100 (${p.date})`}</title>
            </circle>
            {showLabel && (
              <text
                x={p.x}
                y={height - 12}
                textAnchor="middle"
                fill="rgba(255,255,255,0.78)"
                fontSize="11"
                fontFamily="Source Serif 4, Georgia, serif"
              >
                {p.date || p.label}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
