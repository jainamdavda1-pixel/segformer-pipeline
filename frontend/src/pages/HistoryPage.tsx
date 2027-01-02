import { useMemo, useState } from 'react';
import { ArrowUpDown, Search } from 'lucide-react';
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
  const [filter, setFilter] = useState<'all' | 'low' | 'medium' | 'high'>('all');
  const [sortBy, setSortBy] = useState<'date' | 'risk'>('date');
  const [desc, setDesc] = useState(true);

  const filtered = useMemo(() => {
    return records
      .filter((r) => {
        const matchesQuery =
          !query ||
          r.filename.toLowerCase().includes(query.toLowerCase()) ||
          r.document_id.toLowerCase().includes(query.toLowerCase());
        const matchesFilter =
          filter === 'all' ||
          (filter === 'low' && r.risk_level === 'low') ||
          (filter === 'medium' && (r.risk_level === 'medium' || r.risk_level === 'info')) ||
          (filter === 'high' && (r.risk_level === 'high' || r.risk_level === 'critical'));
        return matchesQuery && matchesFilter;
      })
      .sort((a, b) => {
        const cmp =
          sortBy === 'risk'
            ? a.risk_score - b.risk_score
            : new Date(a.analyzed_at).getTime() - new Date(b.analyzed_at).getTime();
        return desc ? -cmp : cmp;
      });
  }, [records, query, filter, sortBy, desc]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analysis History</h1>
        <p className="mt-1 text-sm text-slate-600">
          Search, filter, and reopen verified document sessions.
        </p>
      </div>

      <search>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-4">
          <div className="relative min-w-[240px] flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
            <label htmlFor="history-search" className="sr-only">
              Search filename or document ID
            </label>
            <input
              id="history-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search filename or document ID..."
              className="w-full rounded-md border border-slate-300 py-1.5 pl-9 pr-3 text-sm"
            />
          </div>

          <div className="flex flex-wrap items-center gap-1 rounded-md border border-slate-200 p-0.5 text-xs">
            {(['all', 'low', 'medium', 'high'] as const).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setFilter(k)}
                className={`rounded px-2.5 py-1 capitalize ${
                  filter === k ? 'bg-[#1d4ed8] text-white' : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                {k}
              </button>
            ))}
          </div>
        </div>
      </search>

      {filtered.length === 0 ? (
        <StateBox
          title="No matching analyses"
          description="Try clearing your search query or risk filter."
          actionLabel="Reset Filters"
          onAction={() => {
            setQuery('');
            setFilter('all');
          }}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Outcome</th>
                <th scope="col" className="px-5 py-2.5 font-medium">
                  <button
                    type="button"
                    onClick={() => {
                      if (sortBy === 'risk') setDesc((d) => !d);
                      else setSortBy('risk');
                    }}
                    className="inline-flex items-center gap-1 uppercase hover:text-slate-900"
                  >
                    Risk Score <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th scope="col" className="px-5 py-2.5 font-medium">
                  <button
                    type="button"
                    onClick={() => {
                      if (sortBy === 'date') setDesc((d) => !d);
                      else setSortBy('date');
                    }}
                    className="inline-flex items-center gap-1 uppercase hover:text-slate-900"
                  >
                    Analyzed <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th scope="col" className="px-5 py-2.5 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filtered.map((rec) => (
                <tr key={rec.document_id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3">
                    <div className="font-medium text-slate-900">{rec.filename}</div>
                    <div className="font-mono text-[11px] text-slate-500">{rec.document_id}</div>
                  </td>
                  <td className="px-5 py-3">
                    <RiskIndicator level={rec.risk_level} label={rec.outcome.replace('_', ' ')} />
                  </td>
                  <td className="px-5 py-3 font-mono text-xs tabular-nums">{rec.risk_score}/100</td>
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
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
