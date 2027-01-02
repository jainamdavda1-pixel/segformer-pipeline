import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Info, Loader2 } from 'lucide-react';

const STAGES = [
  'Document validation',
  'PDF rendering',
  'Image preprocessing',
  'Visual forensics',
  'Textual forensics',
  'Metadata forensics',
  'Evidence fusion',
  'AI explanation',
  'Report generation',
];

export interface BatchItemStatus {
  filename: string;
  status: 'queued' | 'running' | 'done' | 'error';
  error?: string;
}

export function AnalysisProgressPage({
  filename,
  batchItems,
  errorMessage,
  onRetry,
}: {
  filename: string;
  activeStageIndex?: number;
  batchItems?: BatchItemStatus[];
  errorMessage?: string | null;
  onRetry?: () => void;
}) {
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    if (errorMessage) return;
    const t = setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [errorMessage, filename]);

  const doneCount = batchItems ? batchItems.filter((b) => b.status === 'done' || b.status === 'error').length : 0;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analysis in Progress</h1>
          <p className="mt-1 font-mono text-xs text-slate-600">
            {batchItems && batchItems.length > 1
              ? `Processing ${Math.min(doneCount + 1, batchItems.length)} of ${batchItems.length}: ${filename}`
              : filename}
          </p>
        </div>
        <div className="rounded border border-slate-200 bg-white px-3 py-1 font-mono text-xs text-slate-700 tabular-nums">
          Elapsed: {elapsedSec}s
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-blue-200 bg-blue-50/70 px-4 py-3 text-xs text-slate-700">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#1d4ed8]" aria-hidden="true" />
        <span>
          <strong>Job-level status:</strong> The backend executes all 9 pipeline stages in a single synchronous request per document and does not stream per-stage progress events.
        </span>
      </div>

      {batchItems && batchItems.length > 1 && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Batch Queue ({doneCount}/{batchItems.length} finished)
          </h2>
          <ul className="mt-2.5 space-y-1.5 text-xs">
            {batchItems.map((item, idx) => (
              <li key={`${item.filename}-${idx}`} className="flex items-center justify-between rounded bg-slate-50 px-3 py-1.5">
                <span className="truncate font-medium text-slate-800">{item.filename}</span>
                <span className="flex items-center gap-1.5 font-mono text-[11px]">
                  {item.status === 'done' && <CheckCircle2 className="h-3.5 w-3.5 text-teal-700" />}
                  {item.status === 'running' && <Loader2 className="h-3.5 w-3.5 animate-spin text-[#1d4ed8]" />}
                  {item.status === 'error' && <AlertCircle className="h-3.5 w-3.5 text-red-600" />}
                  <span className={item.status === 'error' ? 'text-red-700' : 'text-slate-600'}>
                    {item.status}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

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
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-slate-800">
            <Loader2 className="h-4 w-4 animate-spin text-[#1d4ed8]" aria-hidden="true" />
            <span>Executing Forensic Pipeline</span>
          </div>
          <ol className="grid gap-2 sm:grid-cols-3">
            {STAGES.map((label, idx) => (
              <li
                key={label}
                className="flex items-center gap-2 rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-700"
              >
                <span className="font-mono text-[11px] font-semibold text-slate-500">
                  {idx + 1}.
                </span>
                <span>{label}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
