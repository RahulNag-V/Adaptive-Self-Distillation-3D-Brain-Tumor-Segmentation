import React, { useState } from 'react';

const DONUT_SIZE = 168;
const CENTER = DONUT_SIZE / 2;
const RADIUS = 60;
const STROKE_WIDTH = 22;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export default function AnatomicalOverlapChart({
  regions = [],
  totalVolumeCm3 = 0,
  compartmentLabel = 'WT',
  selectedRegionId = null,
  onSelectRegion,
}) {
  const [hoveredId, setHoveredId] = useState(null);

  if (!regions || regions.length === 0) return null;

  let cumulativePct = 0;
  const segments = regions.map((r) => {
    const pct = Math.max(0, Number(r.tumor_overlap_pct) || 0);
    const frac = pct / 100;
    const dashLength = frac * CIRCUMFERENCE;
    const dashOffset = -cumulativePct * CIRCUMFERENCE;
    cumulativePct += frac;
    return {
      ...r,
      pct,
      dashLength,
      dashOffset,
    };
  });

  const activeHover =
    segments.find((s) => s.region_id === hoveredId) ||
    segments.find((s) => s.region_id === selectedRegionId) ||
    null;

  return (
    <div className="space-y-3">
      {/* Interactive Donut Chart */}
      <div className="flex flex-col items-center justify-center py-1">
        <div className="relative flex items-center justify-center" style={{ width: DONUT_SIZE, height: DONUT_SIZE }}>
          <svg
            width={DONUT_SIZE}
            height={DONUT_SIZE}
            viewBox={`0 0 ${DONUT_SIZE} ${DONUT_SIZE}`}
            className="-rotate-90"
            role="img"
            aria-label="Anatomical overlap distribution donut chart"
          >
            <circle
              cx={CENTER}
              cy={CENTER}
              r={RADIUS}
              fill="none"
              stroke="#E2E8F0"
              strokeWidth={STROKE_WIDTH}
            />
            {segments.map((seg) => {
              const isFocused =
                hoveredId === seg.region_id || selectedRegionId === seg.region_id;
              const canSelect = seg.region_id !== 0 && typeof onSelectRegion === 'function';
              return (
                <circle
                  key={seg.region_id}
                  cx={CENTER}
                  cy={CENTER}
                  r={RADIUS}
                  fill="none"
                  stroke={seg.color || '#64748B'}
                  strokeWidth={isFocused ? STROKE_WIDTH + 4 : STROKE_WIDTH}
                  strokeDasharray={`${seg.dashLength} ${CIRCUMFERENCE}`}
                  strokeDashoffset={seg.dashOffset}
                  className={canSelect ? 'cursor-pointer transition-all duration-200' : 'transition-all duration-200'}
                  onMouseEnter={() => setHoveredId(seg.region_id)}
                  onMouseLeave={() => setHoveredId(null)}
                  onClick={() =>
                    canSelect &&
                    onSelectRegion(selectedRegionId === seg.region_id ? null : seg.region_id)
                  }
                >
                  <title>
                    {`${seg.region_name}: ${Number(seg.overlap_cm3).toFixed(2)} cm³ (${seg.pct.toFixed(1)}%)`}
                  </title>
                </circle>
              );
            })}
          </svg>

          {/* Center Readout */}
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none px-4">
            <span className="text-[10px] uppercase tracking-wider text-slate-500">
              {compartmentLabel}
            </span>
            <span className="text-base font-bold text-[#103B5C] tabular-nums leading-tight">
              {Number(totalVolumeCm3 || 0).toFixed(2)}
            </span>
            <span className="text-[10px] text-slate-600">cm³</span>
          </div>
        </div>

        {/* Dynamic Hover / Selection Tooltip Bar */}
        <div className="min-h-[24px] mt-1 text-center text-[11px] text-[#103B5C]">
          {activeHover ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#E2F7F2] border border-[#111111]/20">
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: activeHover.color }}
              />
              <span className="font-semibold">{activeHover.region_name}:</span>
              <span className="tabular-nums">
                {Number(activeHover.overlap_cm3).toFixed(2)} cm³ ({activeHover.pct.toFixed(1)}%)
              </span>
            </span>
          ) : (
            <span className="text-slate-500">Hover or click a region to inspect or highlight</span>
          )}
        </div>
      </div>

      {/* Interactive Region Legend */}
      <div className="divide-y divide-[#111111]/10 border-t border-[#111111]/15">
        {segments.map((seg) => {
          const isSelected = selectedRegionId === seg.region_id;
          const canSelect = seg.region_id !== 0 && typeof onSelectRegion === 'function';
          return (
            <button
              key={seg.region_id}
              type="button"
              disabled={!canSelect}
              onMouseEnter={() => setHoveredId(seg.region_id)}
              onMouseLeave={() => setHoveredId(null)}
              onClick={() => canSelect && onSelectRegion(isSelected ? null : seg.region_id)}
              className={`w-full flex items-center justify-between gap-2 py-2 px-1.5 text-left text-[11.5px] transition-colors ${
                isSelected
                  ? 'bg-[#E2F7F2] text-[#103B5C] font-semibold'
                  : 'hover:bg-white/50 text-[#111827]'
              } ${canSelect ? 'cursor-pointer' : 'cursor-default text-slate-600'}`}
            >
              <span className="flex items-center gap-2 min-w-0">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#111111]/25"
                  style={{ backgroundColor: seg.color || '#64748B' }}
                />
                <span className="leading-snug break-words">{seg.region_name}</span>
              </span>
              <span className="shrink-0 tabular-nums text-[#103B5C] font-semibold">
                {Number(seg.overlap_cm3).toFixed(2)} cm³ · {seg.pct.toFixed(1)}%
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
