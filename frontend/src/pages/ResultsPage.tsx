import { useMemo, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Download } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { DocumentEvidenceViewer } from '../components/viewer/DocumentEvidenceViewer';
import { LLMSecurityCard } from '../components/forensics/LLMSecurityCard';
import { ModuleStatusDashboard } from '../components/forensics/ModuleStatusDashboard';
import { EvidenceCard } from '../components/ui/EvidenceCard';
import { RiskIndicator } from '../components/ui/RiskIndicator';
import { StateBox } from '../components/ui/StateBox';

type TabId = 'overview' | 'visual' | 'textual' | 'financial' | 'metadata' | 'viewer';

const SEVERITY_RANK: Record<string, number> = { critical: 4, high: 3, medium: 2, low: 1, info: 0 };

export function ResultsPage({
  record,
  records,
  onSelectRecord,
  onOpenReport,
  onGoUpload,
}: {
  record: AnalysisRecord | null;
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
  onOpenReport: () => void;
  onGoUpload: () => void;
}) {
  const [tab, setTab] = useState<TabId>('overview');
  const [viewerPage, setViewerPage] = useState(1);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [showRawMetadata, setShowRawMetadata] = useState(false);

  const [moduleFilter, setModuleFilter] = useState<'all' | 'visual_forensics' | 'text_forensics' | 'financial_forensics' | 'metadata_forensics'>('all');
  const [severityFilter, setSeverityFilter] = useState<'all' | 'high' | 'medium' | 'low'>('all');
  const [sortBy, setSortBy] = useState<'confidence' | 'severity' | 'page'>('confidence');

  const handleHighlight = (page: number, evidenceId: string) => {
    setViewerPage(page);
    setSelectedEvidenceId(evidenceId);
    setTab('viewer');
  };

  const findings = record?.findings ?? [];

  const filteredFindings = useMemo(() => {
    return findings
      .filter((f) => moduleFilter === 'all' || f.module === moduleFilter)
      .filter((f) => severityFilter === 'all' || f.severity === severityFilter)
      .sort((a, b) => {
        if (sortBy === 'severity') {
          return (SEVERITY_RANK[b.severity ?? 'medium'] ?? 0) - (SEVERITY_RANK[a.severity ?? 'medium'] ?? 0);
        }
        if (sortBy === 'page') {
          return (a.page ?? 999) - (b.page ?? 999);
        }
        return (b.confidence ?? 0) - (a.confidence ?? 0);
      });
  }, [findings, moduleFilter, severityFilter, sortBy]);

  if (!record) {
    return (
      <StateBox
        title="No document analysed yet"
        description="Upload a PDF or document image to view forensic findings, bounding boxes, and explanations."
        actionLabel="Analyse Document"
        onAction={onGoUpload}
      />
    );
  }

  const chartData = [
    { module: 'Visual', score: Math.round((record.module_scores.visual_forensics ?? 0) * 100) },
    { module: 'Textual', score: Math.round((record.module_scores.text_forensics ?? 0) * 100) },
    { module: 'Financial', score: Math.round((record.module_scores.financial_forensics ?? 0) * 100) },
    { module: 'Metadata', score: Math.round((record.module_scores.metadata_forensics ?? 0) * 100) },
  ];

  const visualFindings = record.findings.filter((f) => f.module === 'visual_forensics');
  const textualFindings = record.findings.filter((f) => f.module === 'text_forensics');
  const financialFindings = record.findings.filter((f) => f.module === 'financial_forensics');
  const metadataFindings = record.findings.filter((f) => f.module === 'metadata_forensics');

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-xl font-bold tracking-tight text-slate-900">{record.filename}</h1>
              <RiskIndicator level={record.risk_level} label={record.outcome.replace('_', ' ')} />
            </div>
            <p className="mt-1 text-xs text-slate-600">{record.reason}</p>
            <div className="mt-2 flex flex-wrap gap-4 font-mono text-[11px] text-slate-500">
              <span>ID: {record.document_id}</span>
              <span>Score: {record.risk_score}/100</span>
              <span>Explanation: {record.explanation_path}</span>
              {record.sha256 && <span>SHA-256: {record.sha256.slice(0, 12)}…</span>}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="case-switcher" className="sr-only">
              Switch document
            </label>
            <select
              id="case-switcher"
              value={record.document_id}
              onChange={(e) => {
                const found = records.find((r) => r.document_id === e.target.value);
                if (found) onSelectRecord(found);
              }}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              {records.map((r) => (
                <option key={r.document_id} value={r.document_id}>
                  {r.filename}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={onOpenReport}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#1d4ed8] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1e40af]"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              View / Export Report
            </button>
          </div>
        </div>

        <div className="mt-4">
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className={`h-full ${
                record.risk_score >= 65
                  ? 'bg-red-600'
                  : record.risk_score >= 30
                    ? 'bg-amber-500'
                    : 'bg-teal-600'
              }`}
              style={{ width: `${Math.min(100, Math.max(4, record.risk_score))}%` }}
            />
          </div>
        </div>
      </div>

      <ModuleStatusDashboard record={record} />

      <LLMSecurityCard assessment={record.security_assessment} />

      <div role="tablist" aria-label="Result sections" className="flex flex-wrap gap-1 border-b border-slate-200">
        {(
          [
            ['overview', 'Evidence Fusion & Overview'],
            ['visual', `Visual Forensics (${visualFindings.length})`],
            ['textual', `OCR & Textual (${textualFindings.length})`],
            ['financial', `Financial (${financialFindings.length})`],
            ['metadata', `Metadata & Structural (${metadataFindings.length})`],
            ['viewer', 'Evidence Viewer'],
          ] as Array<[TabId, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`border-b-2 px-4 py-2.5 text-xs font-medium transition-colors ${
              tab === id
                ? 'border-[#1d4ed8] text-[#1d4ed8]'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Module Strength Scores</h2>
            <div className="mt-4 h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="module" tick={{ fontSize: 12, fill: '#64748b' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: '#64748b' }} />
                  <Tooltip />
                  <Bar dataKey="score" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <h2 className="font-[family-name:var(--font-display)] text-base font-semibold text-slate-900">
                  LLM Explanations
                </h2>
                <span className="rounded bg-blue-50 px-2.5 py-1 font-mono text-xs font-medium text-[#1d4ed8]">
                  {record.explanation_path}
                </span>
              </div>
              {Object.keys(record.explanations ?? {}).length > 0 ? (
                <div className="mt-4 space-y-4">
                  {Object.entries(record.explanations).map(([eid, text]) => (
                    <div
                      key={eid}
                      className="rounded-md border border-slate-200 border-l-4 border-l-[#1d4ed8] bg-slate-50/60 p-4"
                    >
                      <div className="mb-2 flex items-center gap-2">
                        <span className="rounded bg-white px-2 py-0.5 font-mono text-xs font-semibold text-slate-900 ring-1 ring-slate-200">
                          {eid}
                        </span>
                      </div>
                      <div className="space-y-2.5">
                        {text.split(/\n\s*\n/).map((para, i) => (
                          <p key={i} className="text-[14px] leading-[1.65] text-slate-700">
                            {para}
                          </p>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm leading-relaxed text-slate-600">
                  No evidence items were flagged for LLM explanation on this document.
                </p>
              )}
              {record.llm_failures?.length > 0 && (
                <div className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  Fallback notes: {record.llm_failures.join(' | ')}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-slate-700">Filter:</span>
                <select
                  aria-label="Filter by module"
                  value={moduleFilter}
                  onChange={(e) => setModuleFilter(e.target.value as typeof moduleFilter)}
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                >
                  <option value="all">All Modules</option>
                  <option value="visual_forensics">Visual</option>
                  <option value="text_forensics">Textual</option>
                  <option value="financial_forensics">Financial</option>
                  <option value="metadata_forensics">Metadata</option>
                </select>
                <select
                  aria-label="Filter by severity"
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value as typeof severityFilter)}
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                >
                  <option value="all">All Severities</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium text-slate-700">Sort:</span>
                <select
                  aria-label="Sort findings"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                >
                  <option value="confidence">Confidence</option>
                  <option value="severity">Severity</option>
                  <option value="page">Page Number</option>
                </select>
              </div>
            </div>

            {filteredFindings.length === 0 ? (
              <StateBox
                title="No matching findings"
                description="No findings match the current filter, or no modules flagged anomalies. Remember: absence of detected findings does not establish document authenticity."
              />
            ) : (
              filteredFindings.map((f) => (
                <EvidenceCard
                  key={`${f.module}-${f.evidence_id}`}
                  finding={f}
                  moduleLabel={f.module}
                  explanation={record.explanations[f.evidence_id]}
                  timestamp={record.analyzed_at}
                  artifactLabel={f.module === 'visual_forensics' ? 'Heatmap & Mask' : undefined}
                  onHighlight={handleHighlight}
                />
              ))
            )}
          </div>
        </div>
      )}

      {tab === 'visual' && (
        <div className="space-y-4">
          {visualFindings.length === 0 ? (
            <StateBox
              title="No visual tampering regions flagged"
              description="SegFormer-B0 did not flag suspicious regions above threshold on this document. This is inconclusive and not proof of authenticity."
            />
          ) : (
            visualFindings.map((f) => (
              <EvidenceCard
                key={f.evidence_id}
                finding={f}
                moduleLabel="visual_forensics"
                explanation={record.explanations[f.evidence_id]}
                timestamp={record.analyzed_at}
                artifactLabel="Overlay & Mask"
                onHighlight={handleHighlight}
              />
            ))
          )}
        </div>
      )}

      {tab === 'textual' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            {textualFindings.length === 0 ? (
              <StateBox
                title="No textual anomalies detected"
                description="OCR layout and repeated-value heuristics found no anomalies."
              />
            ) : (
              textualFindings.map((f) => (
                <EvidenceCard
                  key={f.evidence_id}
                  finding={f}
                  moduleLabel="text_forensics"
                  explanation={record.explanations[f.evidence_id]}
                  timestamp={record.analyzed_at}
                  onHighlight={handleHighlight}
                />
              ))
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Extracted OCR Text</h2>
            {record.textual_module?.extracted_text?.length ? (
              <div className="dt-scroll mt-3 max-h-96 space-y-2 overflow-y-auto">
                {record.textual_module.extracted_text.map((seg, i) => (
                  <div key={i} className="rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                    <div className="font-medium text-slate-900">{seg.text}</div>
                    <div className="mt-1 flex justify-between font-mono text-[11px] text-slate-500">
                      <span>Page {seg.page}</span>
                      <span>
                        OCR conf: {seg.ocr_confidence !== null ? `${Math.round(seg.ocr_confidence * 100)}%` : 'n/a'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">No extracted OCR segments in this session.</p>
            )}
          </div>
        </div>
      )}

      {tab === 'financial' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            {financialFindings.length === 0 ? (
              <StateBox
                title="No financial arithmetic anomalies detected"
                description="Subtotal, tax, line-item, and repeated-value checks found no inconsistencies."
              />
            ) : (
              financialFindings.map((f) => (
                <EvidenceCard
                  key={f.evidence_id}
                  finding={f}
                  moduleLabel="financial_forensics"
                  explanation={record.explanations[f.evidence_id]}
                  timestamp={record.analyzed_at}
                  onHighlight={handleHighlight}
                />
              ))
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Extracted Financial Fields</h2>
            {record.financial_module?.summary && (
              <div className="mt-2 flex flex-wrap gap-4 font-mono text-xs text-slate-600">
                <span>Calculated: {record.financial_module.summary.calculated_total ?? '—'}</span>
                <span>Declared: {record.financial_module.summary.declared_total ?? '—'}</span>
              </div>
            )}
            {record.financial_module?.extracted_financial_fields?.length ? (
              <div className="dt-scroll mt-3 max-h-96 space-y-2 overflow-y-auto">
                {record.financial_module.extracted_financial_fields.map((fld, i) => (
                  <div key={i} className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                    <div>
                      <span className="font-mono font-semibold text-slate-800">{fld.field}</span>
                      <span className="ml-2 text-slate-500">{fld.raw_text}</span>
                    </div>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {fld.currency ? `${fld.currency} ` : ''}{fld.value}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">No labelled financial rows detected in this document.</p>
            )}
          </div>
        </div>
      )}

      {tab === 'metadata' && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setShowRawMetadata((s) => !s)}
              className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              {showRawMetadata ? 'Hide Raw JSON' : 'Show Raw JSON'}
            </button>
          </div>
          {showRawMetadata ? (
            <pre className="dt-scroll overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-4 font-mono text-xs text-slate-100">
              {JSON.stringify(record.metadata_module ?? { status: record.module_status.metadata_forensics }, null, 2)}
            </pre>
          ) : metadataFindings.length > 0 ? (
            <div className="space-y-3">
              {metadataFindings.map((f) => (
                <EvidenceCard
                  key={f.evidence_id}
                  finding={f}
                  moduleLabel="metadata_forensics"
                  explanation={record.explanations[f.evidence_id]}
                  timestamp={record.analyzed_at}
                />
              ))}
            </div>
          ) : (
            <StateBox
              title={
                record.module_status.metadata_forensics === 'success'
                  ? 'No metadata anomalies detected'
                  : 'Metadata & Structural Forensics Unavailable'
              }
              description={
                record.module_status.metadata_forensics === 'success'
                  ? 'Metadata inspection completed with no suspicious indicators. Click "Show Raw JSON" to inspect extracted properties.'
                  : 'Metadata & Structural Forensics did not return data for this record.'
              }
            />
          )}
        </div>
      )}

      {tab === 'viewer' && (
        <DocumentEvidenceViewer
          record={record}
          page={viewerPage}
          onPageChange={setViewerPage}
          selectedEvidenceId={selectedEvidenceId}
          onSelectEvidence={setSelectedEvidenceId}
        />
      )}
    </div>
  );
}
