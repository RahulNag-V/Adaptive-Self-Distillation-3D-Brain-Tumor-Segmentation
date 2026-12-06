import React from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  FileText,
  Table as TableIcon,
} from "lucide-react";
import type {
  CitationSource,
  NavigationDestination,
  NeuroNavigationEvent,
  RichContentBlock,
} from "../../types/chatbot";

interface RichBlocksProps {
  blocks?: RichContentBlock[];
  citations?: CitationSource[];
  onNavigate?: (event: NeuroNavigationEvent) => void;
}

export const RichBlocks: React.FC<RichBlocksProps> = ({
  blocks = [],
  citations = [],
  onNavigate,
}) => {
  if (blocks.length === 0 && citations.length === 0) return null;

  return (
    <div className="mt-3 space-y-2.5">
      {blocks.map((block, idx) => {
        if (block.type === "report_summary_card") {
          const d = block.data;
          return (
            <div
              key={`summary-${idx}`}
              className="rounded-xl border border-[#CBE6DF] bg-[#F3FBF8] p-3 text-xs text-[#0B1F2A]"
            >
              <div className="mb-1.5 flex items-center justify-between font-semibold text-[#0F766E]">
                <span className="flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5" />
                  {block.title || "Report Summary"}
                </span>
                <span className="rounded-full bg-[#DCF3EC] px-2 py-0.5 text-[10px] font-medium text-[#0B4F4A]">
                  {d.provenance_label}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-x-3 gap-y-1">
                <div>
                  <span className="text-slate-500">Report ID:</span>{" "}
                  <span className="font-mono font-medium">{d.report_id}</span>
                </div>
                <div>
                  <span className="text-slate-500">Date:</span>{" "}
                  <span>{d.analysis_date}</span>
                </div>
                <div>
                  <span className="text-slate-500">Location:</span>{" "}
                  <span className="font-medium">{d.primary_location}</span>
                </div>
                <div>
                  <span className="text-slate-500">Total Volume:</span>{" "}
                  <span className="font-semibold text-[#0F766E]">
                    {d.total_volume}
                  </span>
                </div>
              </div>
            </div>
          );
        }

        if (block.type === "measurement_table" && Array.isArray(block.data.rows)) {
          return (
            <div
              key={`table-${idx}`}
              className="overflow-hidden rounded-xl border border-[#CBE6DF] bg-white text-xs"
            >
              <div className="flex items-center gap-1.5 border-b border-[#E3F2ED] bg-[#F4FBF8] px-3 py-1.5 font-semibold text-[#0B4F4A]">
                <TableIcon className="h-3.5 w-3.5 text-[#0F766E]" />
                {block.title || "Measurements"}
              </div>
              <table className="w-full text-left">
                <tbody>
                  {block.data.rows.map((row: any, rIdx: number) => (
                    <tr
                      key={rIdx}
                      className="border-b border-[#F0F7F4] last:border-none"
                    >
                      <td className="px-3 py-1.5 font-medium text-slate-700">
                        {row.metric}
                      </td>
                      <td className="px-3 py-1.5 font-semibold text-[#0B1F2A]">
                        {row.value}
                      </td>
                      <td className="px-3 py-1.5 text-right">
                        <span
                          className={`rounded-full px-1.5 py-0.5 text-[10px] ${
                            row.status === "available"
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-amber-50 text-amber-700"
                          }`}
                        >
                          {row.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }

        if (block.type === "uncertainty_notice") {
          const missing: string[] = block.data.missing_fields || [];
          return (
            <div
              key={`uncertainty-${idx}`}
              className="rounded-xl border border-amber-200 bg-amber-50/70 p-2.5 text-xs text-amber-950"
            >
              <div className="flex items-center gap-1.5 font-semibold text-amber-800">
                <AlertTriangle className="h-3.5 w-3.5" />
                {block.title || "Uncertainty & Missing Data"}
              </div>
              {block.data.notes && (
                <p className="mt-1 text-[11px]">{block.data.notes}</p>
              )}
              {missing.length > 0 && (
                <p className="mt-1 text-[11px]">
                  <span className="font-medium">Missing fields:</span>{" "}
                  {missing.join(", ")}
                </p>
              )}
            </div>
          );
        }

        if (block.type === "navigation_action" && onNavigate) {
          const dest = block.data.destination as NavigationDestination;
          return (
            <button
              key={`nav-${idx}`}
              type="button"
              onClick={() =>
                onNavigate({ destination: dest, caseId: block.data.case_id })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#BCE3D8] bg-[#E8F7F3] px-2.5 py-1.5 text-xs font-medium text-[#0B4F4A] transition hover:bg-[#D5F0E8]"
            >
              <span>View in Report: {dest.replace(/_/g, " ")}</span>
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          );
        }

        return null;
      })}

      {citations.length > 0 && (
        <details className="rounded-xl border border-slate-200 bg-slate-50/80 px-2.5 py-1.5 text-xs">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 font-semibold text-slate-700">
            <BookOpen className="h-3.5 w-3.5 text-[#0F766E]" />
            Verified References ({citations.length})
          </summary>
          <ul className="mt-1.5 space-y-1">
            {citations.map((c) => (
              <li key={c.source_id} className="flex items-start justify-between gap-2">
                <a
                  href={c.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-[#0F766E] underline decoration-[#0F766E]/40 underline-offset-2 hover:text-[#0B4F4A]"
                >
                  {c.title} — {c.organization}
                </a>
                {c.publication_date && (
                  <span className="shrink-0 text-[10px] text-slate-400">
                    {c.publication_date}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
};
