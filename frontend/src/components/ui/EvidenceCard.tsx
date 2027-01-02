import { Crosshair, Info } from 'lucide-react';
import { EvidenceFinding } from '../../types/docutrust';
import { SeverityText } from './RiskIndicator';

export function EvidenceCard({
  finding,
  moduleLabel,
  explanation,
  onHighlight,
}: {
  finding: EvidenceFinding & { module?: string };
  moduleLabel?: string;
  explanation?: string;
  onHighlight?: (page: number, evidenceId: string) => void;
}) {
  const pct = Math.round((finding.confidence ?? 0) * 100);

  return (
    <article className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
            {finding.evidence_id}
          </span>
          <span className="text-xs font-medium text-slate-700">{finding.type}</span>
          {moduleLabel && (
            <span className="rounded border border-slate-200 px-1.5 py-0.5 text-[11px] text-slate-600">
              {moduleLabel}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">
            {finding.page ? `Page ${finding.page}` : 'Document-level'}
          </span>
          <SeverityText severity={finding.severity} />
          <span className="font-mono text-xs font-semibold text-slate-900 tabular-nums">
            {pct}%
          </span>
        </div>
      </div>

      <p className="mt-2.5 text-sm text-slate-800">{finding.description}</p>
      {explanation && (
        <div className="mt-2 rounded-md border border-blue-100 bg-blue-50/50 px-3 py-2 text-xs text-slate-700">
          <span className="font-semibold text-[#1d4ed8]">LLM Explanation:</span> {explanation}
        </div>
      )}

      <div className="mt-3 grid gap-2 border-t border-slate-100 pt-3 text-xs sm:grid-cols-2">
        <div>
          <span className="text-slate-500">Source: </span>
          <span className="font-mono text-slate-700">{finding.source ?? 'unspecified'}</span>
        </div>
        <div>
          <span className="text-slate-500">Region (page px): </span>
          <span className="font-mono text-slate-700 tabular-nums">
            {finding.bbox ? `[${finding.bbox.join(', ')}]` : 'Non-spatial'}
          </span>
        </div>
      </div>

      {finding.limitations && (
        <div className="mt-3 flex items-start gap-2 rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
          <span>{finding.limitations}</span>
        </div>
      )}

      {finding.bbox && finding.page && onHighlight && (
        <div className="mt-3 flex justify-end">
          <button
            type="button"
            onClick={() => onHighlight(finding.page!, finding.evidence_id)}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-[#1d4ed8] hover:bg-blue-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          >
            <Crosshair className="h-3.5 w-3.5" aria-hidden="true" />
            Highlight on page {finding.page}
          </button>
        </div>
      )}
    </article>
  );
}
