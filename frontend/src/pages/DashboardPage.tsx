import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AnalysisRecord, Investigation } from '../types/docutrust';
import { RiskIndicator } from '../components/ui/RiskIndicator';

export function DashboardPage({
  records,
  investigations,
  onSelectRecord,
  onOpenInvestigations,
  onNewAnalysis,
}: {
  records: AnalysisRecord[];
  investigations: Investigation[];
  onSelectRecord: (rec: AnalysisRecord) => void;
  onOpenInvestigations: () => void;
  onNewAnalysis: () => void;
}) {
  const total = records.length;
  const genuineCount = records.filter((r) => r.outcome === 'likely_genuine').length;
  const manipulatedCount = records.filter((r) => r.outcome === 'likely_manipulated').length;
  const inconclusiveCount = records.filter((r) => r.outcome === 'inconclusive').length;
  const pendingReviews = records.filter((r) => r.outcome !== 'likely_genuine').length;

  const pieData = [
    { name: 'Likely Genuine', value: genuineCount, color: '#0f766e' },
    { name: 'Inconclusive', value: inconclusiveCount, color: '#d97706' },
    { name: 'Likely Manipulated', value: manipulatedCount, color: '#dc2626' },
  ];

  // Build trend strictly from actual stored records grouped by date
  const trendMap = new Map<string, number>();
  for (const r of records) {
    const day = new Date(r.analyzed_at).toISOString().slice(0, 10);
    trendMap.set(day, (trendMap.get(day) ?? 0) + 1);
  }
  const trendData = Array.from(trendMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, docs]) => ({ date, docs }));

  // Module completion rates from actual records
  const moduleStats = (
    ['visual_forensics', 'text_forensics', 'financial_forensics', 'metadata_forensics'] as const
  ).map((mod) => {
    const ok = records.filter((r) => r.module_status[mod] === 'success').length;
    return {
      module: mod.replace('_forensics', ''),
      completedPct: total > 0 ? Math.round((ok / total) * 100) : 0,
    };
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Verification Overview</h1>
          <p className="mt-1 text-sm text-slate-600">
            Trust Documents. Verify Evidence. Live metrics computed from analysed documents in this session.
          </p>
        </div>
        <button
          type="button"
          onClick={onNewAnalysis}
          className="rounded-md bg-[#1d4ed8] px-4 py-2 text-xs font-medium text-white hover:bg-[#1e40af]"
        >
          Analyse New Document
        </button>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5" aria-label="Key metrics">
        {[
          { label: 'Total Documents', value: total, sub: 'Analysed records' },
          { label: 'Likely Genuine', value: genuineCount, sub: 'All modules clear' },
          { label: 'Likely Manipulated', value: manipulatedCount, sub: 'Corroborated findings' },
          { label: 'Inconclusive', value: inconclusiveCount, sub: 'Needs verification' },
          { label: 'Pending Reviews', value: pendingReviews, sub: 'Manual sign-off' },
        ].map((kpi) => (
          <div key={kpi.label} className="rounded-lg border border-slate-200 bg-white p-4">
            <div className="text-xs font-medium text-slate-500">{kpi.label}</div>
            <div className="mt-2 font-mono text-2xl font-semibold text-slate-900 tabular-nums">
              {kpi.value}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">{kpi.sub}</div>
          </div>
        ))}
      </section>

      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Document Processing Trends</h2>
          <div className="mt-4 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trendData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip />
                <Area type="monotone" dataKey="docs" stroke="#1d4ed8" fill="#dbeafe" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Module Completion Rate (%)</h2>
          <div className="mt-4 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={moduleStats}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="module" tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip />
                <Bar dataKey="completedPct" fill="#0f766e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Outcome Distribution</h2>
          <div className="mt-4 h-40">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={38} outerRadius={62} paddingAngle={2}>
                  {pieData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 space-y-1 text-xs">
            {pieData.map((d) => (
              <div key={d.name} className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: d.color }} />
                  {d.name}
                </span>
                <span className="font-mono tabular-nums">{d.value}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white lg:col-span-2">
          <div className="border-b border-slate-200 px-5 py-3.5">
            <h2 className="text-sm font-semibold text-slate-900">Recent Analysis Activity</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                  <th scope="col" className="px-5 py-2.5 font-medium">Outcome</th>
                  <th scope="col" className="px-5 py-2.5 font-medium">Findings</th>
                  <th scope="col" className="px-5 py-2.5 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {records.slice(0, 5).map((rec) => (
                  <tr key={rec.document_id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3">
                      <div className="font-medium text-slate-900">{rec.filename}</div>
                      <div className="font-mono text-[11px] text-slate-500">{rec.document_id}</div>
                    </td>
                    <td className="px-5 py-3">
                      <RiskIndicator level={rec.risk_level} label={rec.outcome.replace('_', ' ')} />
                    </td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-700 tabular-nums">
                      {rec.findings.length}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectRecord(rec)}
                        className="text-xs font-medium text-[#1d4ed8] hover:underline"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Recent Investigations</h2>
            <button
              type="button"
              onClick={onOpenInvestigations}
              className="text-xs font-medium text-[#1d4ed8] hover:underline"
            >
              View all
            </button>
          </div>
          {investigations.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">No active investigations in this session.</p>
          ) : (
            <ul className="mt-3 space-y-2.5 text-xs">
              {investigations.slice(0, 4).map((inv) => (
                <li key={inv.investigation_id} className="rounded border border-slate-200 p-3">
                  <div className="flex justify-between font-mono text-[11px] text-slate-500">
                    <span>{inv.investigation_id}</span>
                    <span>{inv.status}</span>
                  </div>
                  <div className="mt-1 font-medium text-slate-900">{inv.title}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    {inv.document_ids.length} doc(s) · {inv.assigned_reviewer}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}
