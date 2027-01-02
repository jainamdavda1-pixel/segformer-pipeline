import { jsPDF } from 'jspdf';
import { Download, FileJson, Image as ImageIcon, Printer } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { RiskIndicator } from '../components/ui/RiskIndicator';
import { StateBox } from '../components/ui/StateBox';

export function ReportsPage({
  record,
  records,
  onSelectRecord,
  onGoUpload,
}: {
  record: AnalysisRecord | null;
  records: AnalysisRecord[];
  onSelectRecord: (rec: AnalysisRecord) => void;
  onGoUpload: () => void;
}) {
  if (!record) {
    return (
      <StateBox
        title="No report available yet"
        description="Analyse a document first to generate a printable PDF or JSON verification report."
        actionLabel="Analyse Document"
        onAction={onGoUpload}
      />
    );
  }
  const firstArtifact = record.page_artifacts[0];

  const downloadDataUrl = (url: string | undefined, suffix: string) => {
    if (!url) return;
    const a = document.createElement('a');
    a.href = url;
    a.download = `${record.document_id}_${suffix}.png`;
    a.click();
  };

  const exportJson = () => {
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${record.document_id}_evidence_report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportPdf = () => {
    const doc = new jsPDF({ unit: 'pt', format: 'a4' });
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(16);
    doc.text('DocuTrust Forensic Verification Report', 48, 52);

    doc.setFont('helvetica', 'normal');
    doc.setFontSize(10);
    doc.text(`Document: ${record.filename} (${record.document_id})`, 48, 76);
    doc.text(`SHA-256: ${record.sha256 ?? 'Not computed (demo record)'}`, 48, 92);
    doc.text(`Analyzed: ${new Date(record.analyzed_at).toLocaleString()}`, 48, 108);
    doc.text(`Final Assessment: ${record.outcome} | Risk Score: ${record.risk_score}/100`, 48, 124);
    doc.text(
      `Model: ${record.visual_module?.model?.name ?? 'SegFormer-B0'} (${record.visual_module?.model?.version ?? 'segformer_b0_epoch10'})`,
      48,
      140,
    );

    let y = 166;
    const addSection = (title: string, body: string) => {
      if (y > 740) {
        doc.addPage();
        y = 52;
      }
      doc.setFont('helvetica', 'bold');
      doc.text(title, 48, y);
      y += 16;
      doc.setFont('helvetica', 'normal');
      const lines = doc.splitTextToSize(body, 500);
      doc.text(lines, 48, y);
      y += lines.length * 14 + 10;
    };

    addSection('Executive Summary', record.reason);
    addSection(
      'Module Processing Status',
      Object.entries(record.module_status)
        .map(([k, v]) => `${k}: ${v}`)
        .join(' | '),
    );

    if (record.findings.length === 0) {
      addSection('Findings', 'No suspicious findings recorded.');
    } else {
      for (const f of record.findings) {
        const exp = record.explanations[f.evidence_id] ?? f.description;
        addSection(
          `[${f.evidence_id}] ${f.type} (${f.module}, ${f.page ? `p.${f.page}` : 'doc-level'}, conf ${Math.round(f.confidence * 100)}%)`,
          exp,
        );
      }
    }

    addSection(
      'Advisory Disclaimer & Human Review',
      'This AI-assisted forensic assessment is advisory only and is NOT a legal certification of document authenticity. Verify this document with its issuing authority before acting on this report.',
    );

    doc.save(`${record.document_id}_forensic_report.pdf`);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Verification Reports</h1>
          <p className="mt-1 text-sm text-slate-600">
            Export PDF/JSON verification reports and visual forensic artefacts.
          </p>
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
            onClick={exportJson}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <FileJson className="h-3.5 w-3.5" aria-hidden="true" />
            Export JSON
          </button>
          {firstArtifact?.overlay_url && (
            <button
              type="button"
              onClick={() => downloadDataUrl(firstArtifact.overlay_url, 'overlay')}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <ImageIcon className="h-3.5 w-3.5" aria-hidden="true" />
              Overlay PNG
            </button>
          )}
          {firstArtifact?.heatmap_url && (
            <button
              type="button"
              onClick={() => downloadDataUrl(firstArtifact.heatmap_url, 'heatmap')}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Heatmap PNG
            </button>
          )}
          {firstArtifact?.binary_mask_url && (
            <button
              type="button"
              onClick={() => downloadDataUrl(firstArtifact.binary_mask_url, 'mask')}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Mask PNG
            </button>
          )}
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
                DocuTrust Forensic Verification Report
              </div>
              <h2 className="mt-1 text-xl font-bold text-slate-900">{record.filename}</h2>
            </div>
            <RiskIndicator level={record.risk_level} label={record.outcome.replace('_', ' ')} />
          </div>
          <div className="mt-3 grid gap-2 font-mono text-xs text-slate-600 sm:grid-cols-2">
            <div>Analysis ID: {record.document_id}</div>
            <div>Analyzed: {new Date(record.analyzed_at).toLocaleString()}</div>
            <div>SHA-256: {record.sha256 ?? 'Demo record'}</div>
            <div>
              Model: {record.visual_module?.model?.name ?? 'SegFormer-B0'} (
              {record.visual_module?.model?.version ?? 'segformer_b0_epoch10'})
            </div>
          </div>
        </header>

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-slate-900">Executive Summary</h3>
          <p className="mt-1.5 text-sm text-slate-700">{record.reason}</p>
        </section>

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-slate-900">Module Processing Status</h3>
          <div className="mt-2 grid gap-2 sm:grid-cols-3">
            {Object.entries(record.module_status).map(([mod, st]) => (
              <div key={mod} className="flex justify-between rounded border border-slate-200 px-3 py-2 font-mono text-xs">
                <span className="text-slate-600">{mod}</span>
                <span className="font-semibold text-slate-900">{st}</span>
              </div>
            ))}
          </div>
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
                <li key={`${f.module}-${f.evidence_id}`} className="rounded-md border border-slate-200 p-4 text-xs">
                  <div className="flex justify-between font-medium text-slate-900">
                    <span>
                      <span className="font-mono">{f.evidence_id}</span> · {f.type} ({f.module})
                    </span>
                    <span className="font-mono tabular-nums">{Math.round(f.confidence * 100)}%</span>
                  </div>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-800">{f.description}</p>
                  {record.explanations[f.evidence_id] && (
                    <div className="mt-2.5 space-y-1.5 rounded border border-slate-200 border-l-4 border-l-[#1d4ed8] bg-slate-50/70 p-3 text-[13px] leading-[1.6] text-slate-700">
                      <div className="font-semibold text-[#1d4ed8]">
                        LLM Explanation ({record.explanation_path})
                      </div>
                      {record.explanations[f.evidence_id].split(/\n\s*\n/).map((para, idx) => (
                        <p key={idx}>{para}</p>
                      ))}
                    </div>
                  )}
                  {f.limitations && <p className="mt-2 text-xs text-slate-500">Limitation: {f.limitations}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="mt-6 border-t border-slate-200 pt-4 text-xs text-slate-600">
          <div className="font-semibold text-slate-800">Advisory Disclaimer &amp; Human Review</div>
          <p className="mt-1">
            This AI-assisted forensic assessment is advisory only and is not a legal certification of document authenticity. Independent human verification with the issuing authority is required.
          </p>
        </section>
      </article>
    </div>
  );
}
