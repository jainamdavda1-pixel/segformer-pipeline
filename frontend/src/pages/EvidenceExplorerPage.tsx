import { useMemo, useState } from 'react';
import { AnalysisRecord } from '../types/docutrust';
import { EvidenceCard } from '../components/ui/EvidenceCard';
import { StateBox } from '../components/ui/StateBox';

const SEVERITY_RANK: Record<string, number> = { critical: 4, high: 3, medium: 2, low: 1, info: 0 };

export function EvidenceExplorerPage({
  records,
  onInspectInViewer,
}: {
  records: AnalysisRecord[];
  onInspectInViewer: (record: AnalysisRecord, page: number, evidenceId: string) => void;
}) {
  const [moduleFilter, setModuleFilter] = useState<'all' | 'visual_forensics' | 'text_forensics' | 'financial_forensics' | 'metadata_forensics'>('all');
  const [severityFilter, setSeverityFilter] = useState<'all' | 'high' | 'medium' | 'low'>('all');
  const [sortBy, setSortBy] = useState<'confidence' | 'severity' | 'page'>('confidence');

  const items = useMemo(() => {
    const flat = records.flatMap((rec) =>
      rec.findings.map((f) => ({ record: rec, finding: f })),
    );
    return flat
      .filter(({ finding }) => moduleFilter === 'all' || finding.module === moduleFilter)
      .filter(({ finding }) => severityFilter === 'all' || finding.severity === severityFilter)
      .sort((a, b) => {
        if (sortBy === 'severity') {
          return (
            (SEVERITY_RANK[b.finding.severity ?? 'medium'] ?? 0) -
            (SEVERITY_RANK[a.finding.severity ?? 'medium'] ?? 0)
          );
        }
        if (sortBy === 'page') {
          return (a.finding.page ?? 999) - (b.finding.page ?? 999);
        }
        return (b.finding.confidence ?? 0) - (a.finding.confidence ?? 0);
      });
  }, [records, moduleFilter, severityFilter, sortBy]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Evidence Explorer</h1>
        <p className="mt-1 text-sm text-slate-600">
          Filter and sort all forensic findings across analysed documents.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by module"
            value={moduleFilter}
            onChange={(e) => setModuleFilter(e.target.value as typeof moduleFilter)}
            className="rounded border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="all">All Modules</option>
            <option value="visual_forensics">Visual Forensics</option>
            <option value="text_forensics">Textual Forensics</option>
            <option value="financial_forensics">Financial Forensics</option>
            <option value="metadata_forensics">Metadata Forensics</option>
          </select>
          <select
            aria-label="Filter by severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value as typeof severityFilter)}
            className="rounded border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="all">All Severities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-slate-500">{items.length} finding(s)</span>
          <select
            aria-label="Sort findings"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="rounded border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="confidence">Sort: Confidence</option>
            <option value="severity">Sort: Severity</option>
            <option value="page">Sort: Page</option>
          </select>
        </div>
      </div>

      {items.length === 0 ? (
        <StateBox
          title="No findings match filters"
          description="Try clearing your module or severity filters."
        />
      ) : (
        <div className="space-y-4">
          {items.map(({ record, finding }) => (
            <EvidenceCard
              key={`${record.document_id}-${finding.module}-${finding.evidence_id}`}
              finding={finding}
              moduleLabel={`${finding.module} · ${record.filename}`}
              explanation={record.explanations[finding.evidence_id]}
              timestamp={record.analyzed_at}
              onHighlight={(page, eid) => onInspectInViewer(record, page, eid)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
