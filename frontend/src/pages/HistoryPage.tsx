import { useMemo, useState } from 'react';
import { FileText, Search } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { RiskIndicator } from '../components/ui/RiskIndicator';
import { StateBox } from '../components/ui/StateBox';

export function HistoryPage({
  records,
  onSelectRecord,
}: {
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
}) {
  const [query, setQuery] = useState('');
  const [assessmentFilter, setAssessmentFilter] = useState<'all' | 'likely_genuine' | 'likely_manipulated' | 'inconclusive'>('all');
  const [moduleStatusFilter, setModuleStatusFilter] = useState<'all' | 'all_success' | 'has_missing_or_failed'>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sortBy, setSortBy] = useState<'newest' | 'oldest' | 'assessment'>('newest');

  const filtered = useMemo(() => {
    return records
      .filter((r) => {
        const q = query.toLowerCase();
        const matchesQuery =
          !q ||
          r.filename.toLowerCase().includes(q) ||
          r.document_id.toLowerCase().includes(q) ||
          (r.investigation_id ?? '').toLowerCase().includes(q) ||
          (r.assigned_reviewer ?? '').toLowerCase().includes(q);
        const matchesAssessment = assessmentFilter === 'all' || r.outcome === assessmentFilter;
        const statuses = Object.values(r.module_status);
        const allOk = statuses.length > 0 && statuses.every((s) => s === 'success');
        const matchesModuleStatus =
          moduleStatusFilter === 'all' ||
          (moduleStatusFilter === 'all_success' && allOk) ||
          (moduleStatusFilter === 'has_missing_or_failed' && !allOk);
        const ts = new Date(r.analyzed_at).getTime();
        const matchesFrom = !dateFrom || ts >= new Date(dateFrom).getTime();
        const matchesTo = !dateTo || ts <= new Date(`${dateTo}T23:59:59`).getTime();
        return matchesQuery && matchesAssessment && matchesModuleStatus && matchesFrom && matchesTo;
      })
      .sort((a, b) => {
        if (sortBy === 'oldest') {
          return new Date(a.analyzed_at).getTime() - new Date(b.analyzed_at).getTime();
        }
        if (sortBy === 'assessment') {
          return a.outcome.localeCompare(b.outcome);
        }
        return new Date(b.analyzed_at).getTime() - new Date(a.analyzed_at).getTime();
      });
  }, [records, query, assessmentFilter, moduleStatusFilter, dateFrom, dateTo, sortBy]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analysis History</h1>
        <p className="mt-1 text-sm text-slate-600">
          Search, filter, and reopen historical forensic analyses.
        </p>
      </div>

      <search>
        <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-4 text-xs sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            <label htmlFor="history-search" className="sr-only">
              Search filename, analysis ID, investigation ID, or reviewer
            </label>
            <input
              id="history-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search filename, analysis ID, case ID, reviewer..."
              className="w-full rounded-md border border-slate-300 py-1.5 pl-8 pr-3 text-xs"
            />
          </div>

          <select
            aria-label="Filter by assessment"
            value={assessmentFilter}
            onChange={(e) => setAssessmentFilter(e.target.value as typeof assessmentFilter)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="all">All Assessments</option>
            <option value="likely_manipulated">Likely Manipulated</option>
            <option value="inconclusive">Inconclusive</option>
            <option value="likely_genuine">Likely Genuine</option>
          </select>

          <select
            aria-label="Filter by module status"
            value={moduleStatusFilter}
            onChange={(e) => setModuleStatusFilter(e.target.value as typeof moduleStatusFilter)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="all">All Module States</option>
            <option value="all_success">All Modules Completed</option>
            <option value="has_missing_or_failed">Partial / Missing Modules</option>
          </select>

          <select
            aria-label="Sort analyses"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5"
          >
            <option value="newest">Sort: Newest</option>
            <option value="oldest">Sort: Oldest</option>
            <option value="assessment">Sort: Assessment</option>
          </select>

          <div className="flex items-center gap-2 lg:col-span-2">
            <label htmlFor="date-from" className="text-slate-500">From</label>
            <input
              id="date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            />
            <label htmlFor="date-to" className="text-slate-500">To</label>
            <input
              id="date-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            />
          </div>
        </div>
      </search>

      {filtered.length === 0 ? (
        <StateBox
          title="No matching analyses"
          description="Try clearing your search query or filters."
          actionLabel="Reset Filters"
          onAction={() => {
            setQuery('');
            setAssessmentFilter('all');
            setModuleStatusFilter('all');
            setDateFrom('');
            setDateTo('');
          }}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Assessment</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Findings</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Modules</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Reviewer</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Analyzed</th>
                <th scope="col" className="px-5 py-2.5 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filtered.map((rec) => {
                const thumb = rec.page_artifacts[0]?.original_url ?? rec.object_url;
                const okModules = Object.values(rec.module_status).filter((s) => s === 'success').length;
                const totalModules = Object.keys(rec.module_status).length;
                return (
                  <tr key={rec.document_id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-3">
                        {thumb ? (
                          <img
                            src={thumb}
                            alt=""
                            className="h-9 w-7 shrink-0 rounded border border-slate-200 object-cover"
                          />
                        ) : (
                          <div className="flex h-9 w-7 shrink-0 items-center justify-center rounded border border-slate-200 bg-slate-50 text-slate-400">
                            <FileText className="h-3.5 w-3.5" />
                          </div>
                        )}
                        <div>
                          <div className="font-medium text-slate-900">{rec.filename}</div>
                          <div className="font-mono text-[11px] text-slate-500">{rec.document_id}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3">
                      <RiskIndicator level={rec.risk_level} label={rec.outcome.replace('_', ' ')} />
                    </td>
                    <td className="px-5 py-3 font-mono text-xs tabular-nums">{rec.findings.length}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-600 tabular-nums">
                      {okModules}/{totalModules} ok
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-600">
                      {rec.assigned_reviewer ?? 'Unassigned'}
                    </td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-500 tabular-nums">
                      {new Date(rec.analyzed_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectRecord(rec)}
                        className="text-xs font-medium text-[#1d4ed8] hover:underline"
                      >
                        Open Results
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
