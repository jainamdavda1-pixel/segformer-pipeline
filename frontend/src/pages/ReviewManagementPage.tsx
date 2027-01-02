import { useEffect, useState } from 'react';
import { AlertTriangle, ClipboardCheck } from 'lucide-react';
import { AnalysisRecord, AuditEvent, Investigation } from '../types/docutrust';
import { BackendUnsupportedError, listAuditEventsLive } from '../services/api';
import { RiskIndicator } from '../components/ui/RiskIndicator';

export function ReviewManagementPage({
  records,
  investigations,
  isLiveMode,
  apiBaseUrl,
  onSelectRecord,
}: {
  records: AnalysisRecord[];
  investigations: Investigation[];
  isLiveMode: boolean;
  apiBaseUrl: string;
  onSelectRecord: (rec: AnalysisRecord) => void;
}) {
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>(
    investigations.flatMap((i) => i.activity),
  );
  const [auditNotice, setAuditNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!isLiveMode) {
      setAuditEvents(investigations.flatMap((i) => i.activity));
      setAuditNotice(null);
      return;
    }
    listAuditEventsLive(apiBaseUrl)
      .then((ev) => {
        setAuditEvents(ev);
        setAuditNotice(null);
      })
      .catch((err) => {
        if (err instanceof BackendUnsupportedError) {
          setAuditNotice(
            'Live backend does not yet implement GET /api/audit. Audit persistence requires PostgreSQL/backend support.',
          );
          setAuditEvents([]);
        } else {
          setAuditNotice(err instanceof Error ? err.message : 'Failed to load audit log.');
        }
      });
  }, [isLiveMode, apiBaseUrl, investigations]);

  const pendingReviews = records.filter((r) => r.outcome !== 'likely_genuine');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Review Management &amp; Audit Trail
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Track documents awaiting analyst sign-off and inspect system audit events.
        </p>
      </div>

      <section className="rounded-lg border border-slate-200 bg-white">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ClipboardCheck className="h-4 w-4 text-[#1d4ed8]" aria-hidden="true" />
            Pending Manual Reviews ({pendingReviews.length})
          </h2>
        </div>
        <div className="divide-y divide-slate-200">
          {pendingReviews.map((rec) => (
            <div key={rec.document_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-xs">
              <div>
                <div className="font-medium text-slate-900">{rec.filename}</div>
                <div className="font-mono text-[11px] text-slate-500">
                  {rec.document_id} · {rec.findings.length} finding(s)
                </div>
              </div>
              <div className="flex items-center gap-3">
                <RiskIndicator level={rec.risk_level} label={rec.outcome.replace('_', ' ')} />
                <button
                  type="button"
                  onClick={() => onSelectRecord(rec)}
                  className="rounded border border-slate-200 px-2.5 py-1 font-medium text-[#1d4ed8] hover:bg-blue-50"
                >
                  Review
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-900">Audit Trail</h2>
        {auditNotice && (
          <div role="alert" className="mt-3 flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{auditNotice}</span>
          </div>
        )}
        {auditEvents.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">No audit events available.</p>
        ) : (
          <ul className="mt-3 space-y-2 text-xs">
            {auditEvents.map((ev) => (
              <li key={ev.event_id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 bg-slate-50 px-3 py-2">
                <div>
                  <span className="font-semibold text-slate-900">{ev.event_type}</span>
                  <span className="mx-1.5 text-slate-400">·</span>
                  <span className="text-slate-700">{ev.detail}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-500">
                  {ev.actor} · {new Date(ev.timestamp).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
