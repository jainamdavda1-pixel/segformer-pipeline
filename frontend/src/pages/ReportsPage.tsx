import { jsPDF } from 'jspdf';
import { Download, Printer } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { RiskIndicator } from '../components/ui/RiskIndicator';

export function ReportsPage({
  record,
  records,
  onSelectRecord,
}: {
  record: AnalysisRecord;
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
}) {
  const exportPdf = () => {
    const doc = new jsPDF({ unit: 'pt', format: 'a4' });
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(16);
    doc.text('DocuTrust Forensic Analysis Report', 48, 56);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(10);
    doc.text(`Document: ${record.filename} (${record.document_id})`, 48, 80);
    doc.text(`Outcome: ${record.outcome} | Risk Score: ${record.risk_score}/100`, 48, 96);
    doc.text(`Reason: ${record.reason}`, 48, 112);

    let y = 142;
    doc.setFont('helvetica', 'bold');
    doc.text(`Evidence Findings (${record.findings.length})`, 48, y);
    y += 18;
    doc.setFont('helvetica', 'normal');

    for (const f of record.findings) {
      const line = `[${f.evidence_id}] (${f.module}, p.${f.page ?? '-'}) ${f.type}: ${f.description} (${Math.round(
        f.confidence * 100,
      )}%)`;
      const wrapped = doc.splitTextToSize(line, 500);
      doc.text(wrapped, 48, y);
      y += wrapped.length * 14 + 6;
      if (y > 760) {
        doc.addPage();
        y = 56;
      }
    }

    doc.save(`${record.document_id}_forensic_report.pdf`);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Forensic Analysis Report</h1>
          <p className="mt-1 text-sm text-slate-600">Consolidated, print-ready evidence summary.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select report document"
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
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            Print
          </button>
          <button
            type="button"
            onClick={exportPdf}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#1d4ed8] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1e40af]"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export PDF
          </button>
        </div>
      </div>

      <article className="mx-auto max-w-4xl rounded-lg border border-slate-200 bg-white p-8">
        <header className="border-b border-slate-200 pb-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="font-mono text-xs uppercase tracking-wider text-slate-500">
                DocuTrust Forensic Report
              </div>
              <h2 className="mt-1 text-xl font-bold text-slate-900">{record.filename}</h2>
            </div>
            <RiskIndicator level={record.risk_level} label={record.outcome.replace('_', ' ')} />
          </div>
          <div className="mt-3 grid gap-2 font-mono text-xs text-slate-600 sm:grid-cols-3">
            <div>Document ID: {record.document_id}</div>
            <div>Risk Score: {record.risk_score}/100</div>
            <div>Analyzed: {new Date(record.analyzed_at).toLocaleString()}</div>
          </div>
        </header>

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-slate-900">Assessment Summary</h3>
          <p className="mt-1.5 text-sm text-slate-700">{record.reason}</p>
        </section>

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-slate-900">
            Evidence Ledger ({record.findings.length})
          </h3>
          {record.findings.length === 0 ? (
            <p className="mt-2 text-xs text-slate-600">No suspicious regions or textual anomalies recorded.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {record.findings.map((f) => (
                <li key={`${f.module}-${f.evidence_id}`} className="rounded-md border border-slate-200 p-3 text-xs">
                  <div className="flex justify-between font-medium text-slate-900">
                    <span>
                      <span className="font-mono">{f.evidence_id}</span> · {f.type} ({f.module})
                    </span>
                    <span className="font-mono tabular-nums">{Math.round(f.confidence * 100)}%</span>
                  </div>
                  <p className="mt-1 text-slate-700">{f.description}</p>
                  {record.explanations[f.evidence_id] && (
                    <p className="mt-1 text-slate-800">
                      <span className="font-semibold">LLM Explanation ({record.explanation_path}):</span>{' '}
                      {record.explanations[f.evidence_id]}
                    </p>
                  )}
                  {f.limitations && <p className="mt-1 text-slate-500">Limitation: {f.limitations}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="mt-6 border-t border-slate-200 pt-4 text-xs text-slate-600">
          <div className="font-semibold text-slate-800">Limitations &amp; Governance</div>
          <p className="mt-1">
            This is an automated research-prototype assessment, not proof of forgery or authenticity. Independent human verification with the issuing authority is required.
          </p>
        </section>
      </article>
    </div>
  );
}
