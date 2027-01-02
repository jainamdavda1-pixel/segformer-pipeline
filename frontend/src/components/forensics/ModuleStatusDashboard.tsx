import { AlertCircle, CheckCircle2, Clock, MinusCircle, XCircle } from 'lucide-react';
import { AnalysisRecord, ModuleStatus } from '../../types/docutrust';

type DisplayState = 'Completed' | 'Failed' | 'Processing' | 'Not available' | 'Not implemented' | 'Skipped';

function mapStatus(raw?: ModuleStatus): DisplayState {
  if (raw === 'success') return 'Completed';
  if (raw === 'partial') return 'Completed';
  if (raw === 'failed' || raw === 'invalid_output') return 'Failed';
  if (raw === 'unsupported') return 'Skipped';
  if (raw === 'missing') return 'Not available';
  return 'Not implemented';
}

function StateBadge({ state }: { state: DisplayState }) {
  const cfg = {
    Completed: { Icon: CheckCircle2, cls: 'border-emerald-200 bg-emerald-50 text-emerald-700' },
    Failed: { Icon: XCircle, cls: 'border-red-200 bg-red-50 text-red-700' },
    Processing: { Icon: Clock, cls: 'border-blue-200 bg-blue-50 text-[#1d4ed8]' },
    'Not available': { Icon: AlertCircle, cls: 'border-amber-200 bg-amber-50 text-amber-800' },
    'Not implemented': { Icon: MinusCircle, cls: 'border-slate-200 bg-slate-100 text-slate-600' },
    Skipped: { Icon: MinusCircle, cls: 'border-slate-200 bg-slate-100 text-slate-600' },
  }[state];
  const { Icon, cls } = cfg;
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${cls}`}>
      <Icon className="h-3 w-3" aria-hidden="true" />
      {state}
    </span>
  );
}

export function ModuleStatusDashboard({ record }: { record: AnalysisRecord }) {
  const visualFindings = record.findings.filter((f) => f.module === 'visual_forensics');
  const textualFindings = record.findings.filter((f) => f.module === 'text_forensics');
  const financialFindings = record.findings.filter((f) => f.module === 'financial_forensics');
  const metadataFindings = record.findings.filter((f) => f.module === 'metadata_forensics');

  const visualState = mapStatus(record.module_status.visual_forensics);
  const textualState = mapStatus(record.module_status.text_forensics);
  const financialState = mapStatus(record.module_status.financial_forensics);
  const metadataState = mapStatus(record.module_status.metadata_forensics);
  const fusionState: DisplayState = record.outcome ? 'Completed' : 'Not available';
  const llmState: DisplayState =
    record.explanation_path && record.explanation_path !== 'rule_based'
      ? 'Completed'
      : record.llm_failures?.length
        ? 'Failed'
        : record.explanation_path === 'rule_based'
          ? 'Skipped'
          : 'Not available';

  return (
    <section aria-label="Forensic module status" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">Visual Forensics</h3>
          <StateBadge state={visualState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between">
            <dt>Model</dt>
            <dd className="font-mono text-slate-900">{record.visual_module?.model?.name ?? 'SegFormer-B0'}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Version</dt>
            <dd className="font-mono text-slate-900">{record.visual_module?.model?.version ?? 'epoch10'}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Regions</dt>
            <dd className="font-mono font-semibold text-slate-900 tabular-nums">{visualFindings.length}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">Textual Forensics</h3>
          <StateBadge state={textualState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between">
            <dt>OCR Segments</dt>
            <dd className="font-mono text-slate-900 tabular-nums">
              {record.textual_module?.extracted_text?.length ?? 0}
            </dd>
          </div>
          <div className="flex justify-between">
            <dt>Anomalies</dt>
            <dd className="font-mono font-semibold text-slate-900 tabular-nums">{textualFindings.length}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Status</dt>
            <dd className="font-mono text-slate-800">{record.module_status.text_forensics ?? 'missing'}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">Financial Forensics</h3>
          <StateBadge state={financialState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between">
            <dt>Fields Detected</dt>
            <dd className="font-mono text-slate-900 tabular-nums">
              {record.financial_module?.summary?.fields_detected ?? 0}
            </dd>
          </div>
          <div className="flex justify-between">
            <dt>Anomalies</dt>
            <dd className="font-mono font-semibold text-slate-900 tabular-nums">{financialFindings.length}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Declared Total</dt>
            <dd className="font-mono text-slate-800 tabular-nums">
              {record.financial_module?.summary?.declared_total ?? '—'}
            </dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">Metadata Forensics</h3>
          <StateBadge state={metadataState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between">
            <dt>Availability</dt>
            <dd className="font-mono text-slate-900">
              {metadataState === 'Not available' ? 'Missing' : 'Active'}
            </dd>
          </div>
          <div className="flex justify-between">
            <dt>Findings</dt>
            <dd className="font-mono font-semibold text-slate-900 tabular-nums">{metadataFindings.length}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Status</dt>
            <dd className="font-mono text-slate-800">{record.module_status.metadata_forensics ?? 'missing'}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">Evidence Fusion</h3>
          <StateBadge state={fusionState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between">
            <dt>Reviewed</dt>
            <dd className="font-mono text-slate-900 tabular-nums">{record.findings.length} item(s)</dd>
          </div>
          <div className="flex justify-between">
            <dt>Outcome</dt>
            <dd className="font-mono font-semibold text-slate-900">{record.outcome}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Fusion Score</dt>
            <dd className="font-mono text-slate-800 tabular-nums">{record.total_score}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-slate-900">AI Explanation</h3>
          <StateBadge state={llmState} />
        </div>
        <dl className="mt-3 space-y-1 text-slate-600">
          <div className="flex justify-between gap-2">
            <dt>Engine</dt>
            <dd className="truncate font-mono text-slate-900">{record.explanation_path}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Explanations</dt>
            <dd className="font-mono font-semibold text-slate-900 tabular-nums">
              {Object.keys(record.explanations ?? {}).length}
            </dd>
          </div>
          <div className="flex justify-between">
            <dt>Fallback</dt>
            <dd className="font-mono text-slate-800">{record.llm_failures?.length ? 'Yes' : 'None'}</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
