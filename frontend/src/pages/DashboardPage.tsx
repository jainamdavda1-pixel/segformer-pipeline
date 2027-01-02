import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AnalysisRecord } from '../types/docutrust';
import { RiskIndicator } from '../components/ui/RiskIndicator';

const VOLUME_DATA = [
  { day: 'Mon', docs: 12 },
  { day: 'Tue', docs: 19 },
  { day: 'Wed', docs: 15 },
  { day: 'Thu', docs: 24 },
  { day: 'Fri', docs: 21 },
  { day: 'Sat', docs: 9 },
  { day: 'Sun', docs: 14 },
];

export function DashboardPage({
  records,
  onSelectRecord,
  onNewAnalysis,
}: {
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
  onNewAnalysis: () => void;
}) {
  const total = records.length;
  const lowCount = records.filter((r) => r.risk_level === 'low').length;
  const reviewCount = records.filter((r) => r.risk_level === 'medium' || r.risk_level === 'info').length;
  const highCount = records.filter((r) => r.risk_level === 'high' || r.risk_level === 'critical').length;

  const pieData = [
    { name: 'Low Risk', value: Math.max(0, lowCount), color: '#0f766e' },
    { name: 'Requires Review', value: Math.max(0, reviewCount), color: '#d97706' },
    { name: 'High Risk', value: Math.max(0, highCount), color: '#dc2626' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Verification Overview</h1>
          <p className="mt-1 text-sm text-slate-600">
            Trust Documents. Verify Evidence. Summary of visual, textual, and fused forensic checks.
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

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Key metrics">
        {[
          { label: 'Total Documents', value: total, sub: 'In current session' },
          { label: 'Low-Risk / Cleared', value: lowCount, sub: 'No strong warning signs' },
          { label: 'Requires Review', value: reviewCount, sub: 'Inconclusive / partial' },
          { label: 'High Risk', value: highCount, sub: 'Corroborated findings' },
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
        <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold text-slate-900">Weekly Verification Volume</h2>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={VOLUME_DATA}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 12, fill: '#64748b' }} />
                <Tooltip />
                <Area type="monotone" dataKey="docs" stroke="#1d4ed8" fill="#dbeafe" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Risk Distribution</h2>
          <div className="mt-4 h-44">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={42} outerRadius={68} paddingAngle={2}>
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

      <section className="rounded-lg border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-900">Recent Documents</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Outcome</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Risk Score</th>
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
                  <td className="px-5 py-3 font-mono text-xs text-slate-800 tabular-nums">
                    {rec.risk_score}/100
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
      </section>
    </div>
  );
}
