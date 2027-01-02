import { Crosshair, Info } from 'lucide-react';
import { EvidenceFinding } from '../../types/docutrust';
import { SeverityText } from './RiskIndicator';

export function EvidenceCard({
  finding,
  moduleLabel,
  explanation,
  timestamp,
  artifactLabel,
  onHighlight,
}: {
  finding: EvidenceFinding & { module?: string };
  moduleLabel?: string;
  explanation?: string;
  timestamp?: string;
  artifactLabel?: string;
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
          {artifactLabel && (
            <span className="rounded bg-blue-50 px-1.5 py-0.5 font-mono text-[10px] text-[#1d4ed8]">
              {artifactLabel}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">
            {finding.page ? `Page ${finding.page}` : 'Document-level'}
          </span>
          <SeverityText severity={finding.severity} />
          <span
            title="Uncalibrated model/rule confidence (distinct from severity)"
            className="font-mono text-xs font-semibold text-slate-900 tabular-nums"
          >
            Conf: {pct}%
          </span>
        </div>
      </div>

      <p className="mt-3 text-[14px] font-medium leading-relaxed text-slate-900">{finding.description}</p>
      {explanation && (
        <div className="mt-3.5 space-y-2 rounded-md border border-slate-200 border-l-4 border-l-[#1d4ed8] bg-slate-50/70 px-4 py-3.5">
          <div className="font-[family-name:var(--font-display)] text-xs font-semibold uppercase tracking-wide text-[#1d4ed8]">
            LLM Explanation
          </div>
          {explanation.split(/\n\s*\n/).map((para, idx) => (
            <p key={idx} className="text-[14px] leading-[1.65] text-slate-700">
              {para}
            </p>
          ))}
        </div>
      )}

      <div className="mt-3 grid gap-2 border-t border-slate-100 pt-3 text-xs sm:grid-cols-3">
        <div>
          <span className="text-slate-500">Source: </span>
          <span className="font-mono text-slate-700">{finding.source ?? 'unspecified'}</span>
        </div>
        <div>
          <span className="text-slate-500">Region (px): </span>
          <span className="font-mono text-slate-700 tabular-nums">
            {finding.bbox ? `[${finding.bbox.join(', ')}]` : 'Non-spatial'}
          </span>
        </div>
        <div>
          <span className="text-slate-500">Area / Time: </span>
          <span className="font-mono text-slate-700 tabular-nums">
            {finding.area_percentage !== undefined ? `${finding.area_percentage.toFixed(2)}%` : '—'}
            {timestamp ? ` · ${new Date(timestamp).toLocaleTimeString()}` : ''}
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
