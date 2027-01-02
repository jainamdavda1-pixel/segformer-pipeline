import { useState } from 'react';
import { ChevronDown, ChevronUp, ShieldAlert, ShieldCheck, ShieldOff, ShieldQuestion } from 'lucide-react';
import { SecurityAssessment, SecurityStatus } from '../../types/docutrust';

const STATUS_META: Record<
  SecurityStatus,
  {
    label: string;
    badgeClass: string;
    borderClass: string;
    Icon: typeof ShieldCheck;
  }
> = {
  safe: {
    label: 'Safe',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    borderClass: 'border-l-emerald-600',
    Icon: ShieldCheck,
  },
  suspicious: {
    label: 'Suspicious',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
    borderClass: 'border-l-amber-500',
    Icon: ShieldAlert,
  },
  high_risk: {
    label: 'High Risk',
    badgeClass: 'bg-red-50 text-red-700 border-red-200',
    borderClass: 'border-l-red-600',
    Icon: ShieldAlert,
  },
  blocked: {
    label: 'Blocked',
    badgeClass: 'bg-red-100 text-red-800 border-red-300',
    borderClass: 'border-l-red-700',
    Icon: ShieldOff,
  },
  not_assessed: {
    label: 'Not Assessed',
    badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    borderClass: 'border-l-slate-400',
    Icon: ShieldQuestion,
  },
};

export function LLMSecurityCard({ assessment }: { assessment?: SecurityAssessment }) {
  const [expanded, setExpanded] = useState(Boolean(assessment?.injection_detected));

  const effective: SecurityAssessment = assessment ?? {
    status: 'not_assessed',
    injection_detected: false,
    highest_severity: 'none',
    risk_score: 0,
    threat_categories: [],
    finding_count: 0,
    findings: [],
    active_content_markers: [],
    hidden_text_pages: [],
    actions_taken: [],
    output_validation_status: 'not_run',
    verdict_integrity_preserved: true,
    limitations:
      'LLM security assessment data is not present on this legacy or demo record.',
  };

  const meta = STATUS_META[effective.status] ?? STATUS_META.not_assessed;
  const Icon = meta.Icon;

  return (
    <section
      aria-label="LLM Security Assessment"
      className={`rounded-lg border border-slate-200 border-l-4 ${meta.borderClass} bg-white p-5`}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="font-[family-name:var(--font-display)] text-sm font-semibold text-slate-900">
              LLM Security Assessment
            </h2>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.badgeClass}`}
            >
              <Icon className="h-3.5 w-3.5" />
              {meta.label}
            </span>
            <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700">
              Validation: {effective.output_validation_status}
            </span>
          </div>
          <p className="text-xs text-slate-600">
            Independent AI-security posture check (prompt injection, hidden text, active PDF markers, and verdict-integrity enforcement). Separate from document authenticity.
          </p>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
              Injection Risk
            </div>
            <div className="font-mono text-sm font-semibold tabular-nums text-slate-900">
              {Math.round(effective.risk_score * 100)}%
              <span className="ml-1.5 text-xs font-normal text-slate-500">
                ({effective.highest_severity})
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            {expanded ? (
              <>
                Hide Details <ChevronUp className="h-3.5 w-3.5" />
              </>
            ) : (
              <>
                Details ({effective.finding_count}) <ChevronDown className="h-3.5 w-3.5" />
              </>
            )}
          </button>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
          Injection Detected:{' '}
          <strong className="font-mono">
            {effective.injection_detected ? 'Yes' : 'No'}
          </strong>
        </span>
        <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
          Verdict Integrity:{' '}
          <strong className="font-mono text-emerald-700">
            {effective.verdict_integrity_preserved ? 'Preserved (Fusion Lock)' : 'Alert'}
          </strong>
        </span>
        {effective.threat_categories.map((cat) => (
          <span
            key={cat}
            className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[11px] text-amber-800"
          >
            {cat}
          </span>
        ))}
      </div>

      {effective.human_summary && (
        <div className="mt-4 rounded-md border border-slate-200 bg-slate-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-900">
              Plain-English Security Summary
            </span>
            {effective.explanation_source && effective.explanation_source !== 'none' && (
              <span className="rounded bg-blue-50 px-2 py-0.5 font-mono text-[11px] text-[#1d4ed8]">
                {effective.explanation_source}
              </span>
            )}
          </div>
          <p className="mt-1.5 text-[14px] leading-relaxed text-slate-700">
            {effective.human_summary}
          </p>
        </div>
      )}

      {expanded && (
        <div className="mt-4 space-y-4 border-t border-slate-100 pt-4 text-xs">
          {effective.human_explanations && effective.human_explanations.length > 0 && (
            <div className="space-y-3">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                Detailed Attack Explanations ({effective.human_explanations.length})
              </div>
              {effective.human_explanations.map((item) => (
                <div
                  key={`human-exp-${item.attack_index}`}
                  className="rounded-md border border-slate-200 border-l-4 border-l-amber-500 bg-white p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-[family-name:var(--font-display)] text-sm font-semibold text-slate-900">
                      {item.title}
                    </h3>
                    <div className="flex items-center gap-2 font-mono text-[11px] text-slate-600">
                      {item.page != null && (
                        <span className="rounded bg-slate-100 px-2 py-0.5">
                          Page {item.page}
                        </span>
                      )}
                      <span className="rounded bg-slate-100 px-2 py-0.5">
                        {item.location}
                      </span>
                      <span className="rounded bg-amber-50 px-2 py-0.5 uppercase text-amber-800">
                        {item.severity}
                      </span>
                    </div>
                  </div>
                  <p className="mt-2 text-[14px] leading-relaxed text-slate-700">
                    {item.plain_explanation}
                  </p>
                </div>
              ))}
            </div>
          )}

          {effective.actions_taken.length > 0 && (
            <div>
              <div className="font-semibold text-slate-700">Security Controls Applied</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {effective.actions_taken.map((act) => (
                  <span
                    key={act}
                    className="rounded bg-blue-50 px-2 py-0.5 font-mono text-[11px] text-[#1d4ed8]"
                  >
                    {act}
                  </span>
                ))}
              </div>
            </div>
          )}

          {effective.findings.length > 0 ? (
            <div className="space-y-2">
              <div className="font-semibold text-slate-700">
                Detected Security Findings ({effective.findings.length})
              </div>
              {effective.findings.map((f, idx) => (
                <div
                  key={`${f.threat_category}-${idx}`}
                  className="rounded-md border border-slate-200 bg-slate-50/70 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-slate-800">
                      {f.threat_category}
                    </span>
                    <div className="flex items-center gap-2 font-mono text-[11px] text-slate-600">
                      {f.page != null && <span>Page {f.page}</span>}
                      <span>Location: {f.location}</span>
                      <span className="uppercase">{f.severity}</span>
                      <span>Risk: {Math.round(f.risk_score * 100)}%</span>
                    </div>
                  </div>
                  <p className="mt-1 text-slate-700">{f.reason}</p>
                  {f.snippet && (
                    <p className="mt-1 rounded bg-white px-2 py-1 font-mono text-[11px] text-slate-600">
                      Redacted snippet: {f.snippet}
                    </p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-slate-600">
              No prompt injection, hidden instruction, or active script markers were detected.
            </p>
          )}

          <p className="rounded bg-slate-50 p-2.5 text-[11px] leading-relaxed text-slate-600">
            <strong>Security Limitation:</strong> {effective.limitations}
          </p>
        </div>
      )}
    </section>
  );
}
