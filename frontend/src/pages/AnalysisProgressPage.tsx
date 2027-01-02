import { CheckCircle2, Loader2 } from 'lucide-react';

const STAGES = [
  { id: 'visual', title: 'Visual Forensics', desc: 'SegFormer-B0 512×512 segmentation & connected-component localisation' },
  { id: 'textual', title: 'OCR & Textual Forensics', desc: 'Text extraction, layout alignment & repeated-value consistency' },
  { id: 'metadata', title: 'Metadata & Structural Forensics', desc: 'PDF structure, dates & signature status (missing if not installed)' },
  { id: 'fusion', title: 'Evidence Fusion & LLM', desc: 'Contract validation, rule-based ledger scoring & explanation' },
];

export function AnalysisProgressPage({
  filename,
  activeStageIndex,
  errorMessage,
  onRetry,
}: {
  filename: string;
  activeStageIndex: number;
  errorMessage?: string | null;
  onRetry?: () => void;
}) {
  const pct = Math.min(100, Math.round(((activeStageIndex + 1) / STAGES.length) * 100));

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analysis in Progress</h1>
        <p className="mt-1 font-mono text-xs text-slate-600">{filename}</p>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between text-xs font-medium text-slate-700">
          <span>Overall Pipeline Progress</span>
          <span className="font-mono tabular-nums">{pct}%</span>
        </div>
        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
          <div className="h-full bg-[#1d4ed8] transition-all duration-300" style={{ width: `${pct}%` }} />
        </div>
      </div>

      {errorMessage ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-5 text-sm text-red-800">
          <div className="font-semibold">Analysis Failed</div>
          <p className="mt-1 text-xs">{errorMessage}</p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-3 rounded-md bg-red-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-800"
            >
              Back to Upload
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {STAGES.map((stage, idx) => {
            const done = idx < activeStageIndex;
            const current = idx === activeStageIndex;
            return (
              <div
                key={stage.id}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4"
              >
                <div className="flex items-center gap-3">
                  {done ? (
                    <CheckCircle2 className="h-5 w-5 text-teal-700" aria-hidden="true" />
                  ) : current ? (
                    <Loader2 className="h-5 w-5 animate-spin text-[#1d4ed8]" aria-hidden="true" />
                  ) : (
                    <span className="h-5 w-5 rounded-full border border-slate-300" />
                  )}
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{stage.title}</div>
                    <div className="text-xs text-slate-500">{stage.desc}</div>
                  </div>
                </div>
                <span className="font-mono text-xs text-slate-500">
                  {done ? 'Completed' : current ? 'Running…' : 'Queued'}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
