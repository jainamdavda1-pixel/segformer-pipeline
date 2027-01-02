import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Download } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { DocumentEvidenceViewer } from '../components/viewer/DocumentEvidenceViewer';
import { EvidenceCard } from '../components/ui/EvidenceCard';
import { RiskIndicator } from '../components/ui/RiskIndicator';
import { StateBox } from '../components/ui/StateBox';

type TabId = 'overview' | 'visual' | 'textual' | 'metadata' | 'viewer';

export function ResultsPage({
  record,
  records,
  onSelectRecord,
  onOpenReport,
}: {
  record: AnalysisRecord;
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
  onOpenReport: () => void;
}) {
  const [tab, setTab] = useState<TabId>('overview');
  const [viewerPage, setViewerPage] = useState(1);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [showRawMetadata, setShowRawMetadata] = useState(false);

  const handleHighlight = (page: number, evidenceId: string) => {
    setViewerPage(page);
    setSelectedEvidenceId(evidenceId);
    setTab('viewer');
  };

  const chartData = [
    { module: 'Visual', score: Math.round((record.module_scores.visual_forensics ?? 0) * 100) },
    { module: 'Textual', score: Math.round((record.module_scores.text_forensics ?? 0) * 100) },
    { module: 'Metadata', score: Math.round((record.module_scores.metadata_forensics ?? 0) * 100) },
  ];

  const visualFindings = record.findings.filter((f) => f.module === 'visual_forensics');
  const textualFindings = record.findings.filter((f) => f.module === 'text_forensics');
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

      <div role="tablist" aria-label="Result sections" className="flex flex-wrap gap-1 border-b border-slate-200">
        {(
          [
            ['overview', 'Evidence Fusion & Overview'],
            ['visual', `Visual Forensics (${visualFindings.length})`],
            ['textual', `OCR & Textual (${textualFindings.length})`],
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
            <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-3 text-xs">
              {Object.entries(record.module_status).map(([mod, st]) => (
                <div key={mod} className="flex justify-between">
                  <span className="font-mono text-slate-600">{mod}</span>
                  <span className="font-mono font-medium text-slate-800">{st}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-3 lg:col-span-2">
            <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                <span className="text-sm font-semibold text-slate-900">LLM Explanation</span>
                <span className="rounded bg-blue-50 px-2 py-0.5 font-mono text-[11px] font-medium text-[#1d4ed8]">
                  {record.explanation_path}
                </span>
              </div>
              {Object.keys(record.explanations ?? {}).length > 0 ? (
                <ul className="mt-2.5 space-y-2">
                  {Object.entries(record.explanations).map(([eid, text]) => (
                    <li key={eid} className="flex items-start gap-2 text-slate-700">
                      <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-slate-800">
                        {eid}
                      </span>
                      <span className="leading-relaxed">{text}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-slate-600">
                  No evidence items were flagged for LLM explanation on this document.
                </p>
              )}
              {record.llm_failures?.length > 0 && (
                <div className="mt-2.5 rounded bg-amber-50 px-2.5 py-1.5 text-amber-800">
                  Fallback notes: {record.llm_failures.join(' | ')}
                </div>
              )}
            </div>
            {record.findings.length === 0 ? (
              <StateBox
                title="No suspicious findings recorded"
                description="No modules reported anomalies above threshold. Remember: absence of detected findings does not establish document authenticity."
              />
            ) : (
              record.findings.map((f) => (
                <EvidenceCard
                  key={`${f.module}-${f.evidence_id}`}
                  finding={f}
                  moduleLabel={f.module}
                  explanation={record.explanations[f.evidence_id]}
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
              <p className="mt-2 text-xs text-slate-500">
                No extracted OCR segments in this session (install PaddleOCR in Python 3.10/3.11 for live OCR).
              </p>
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
