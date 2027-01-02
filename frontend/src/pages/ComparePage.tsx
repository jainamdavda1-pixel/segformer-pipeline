import { useEffect, useState } from 'react';
import { ArrowRightLeft, Download, GitCompareArrows } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { compareDocumentsLive, DocumentComparisonResult } from '../services/api';
import { RiskIndicator } from '../components/ui/RiskIndicator';
import { StateBox } from '../components/ui/StateBox';

function compareLocally(docA: AnalysisRecord, docB: AnalysisRecord): DocumentComparisonResult {
  const textA = (docA.textual_module?.extracted_text ?? []).map((s) => s.text.trim()).filter(Boolean);
  const textB = (docB.textual_module?.extracted_text ?? []).map((s) => s.text.trim()).filter(Boolean);
  const setA = new Set(textA);
  const setB = new Set(textB);
  const onlyInA = textA.filter((t) => !setB.has(t));
  const onlyInB = textB.filter((t) => !setA.has(t));
  const commonCount = textA.filter((t) => setB.has(t)).length;

  const typesA = new Set(docA.findings.map((f) => f.type));
  const typesB = new Set(docB.findings.map((f) => f.type));
  const onlyInATypes = Array.from(typesA).filter((t) => !typesB.has(t)).sort();
  const onlyInBTypes = Array.from(typesB).filter((t) => !typesA.has(t)).sort();
  const sharedTypes = Array.from(typesA).filter((t) => typesB.has(t)).sort();

  const delta = docB.risk_score - docA.risk_score;
  const summary: string[] = [
    `Risk score changed by ${delta >= 0 ? `+${delta}` : delta} points (${docA.risk_score} → ${docB.risk_score}); outcomes are '${docA.outcome}' vs '${docB.outcome}'.`,
  ];
  if (onlyInA.length || onlyInB.length) {
    summary.push(
      `OCR text differs: ${onlyInA.length} segment(s) unique to baseline and ${onlyInB.length} unique to comparison.`,
    );
  }
  if (docA.findings.length !== docB.findings.length || onlyInATypes.length || onlyInBTypes.length) {
    summary.push(
      `Forensic findings differ: ${docA.findings.length} in baseline vs ${docB.findings.length} in comparison.`,
    );
  }

  return {
    doc_a: {
      document_id: docA.document_id,
      filename: docA.filename,
      outcome: docA.outcome,
      risk_score: docA.risk_score,
      finding_count: docA.findings.length,
    },
    doc_b: {
      document_id: docB.document_id,
      filename: docB.filename,
      outcome: docB.outcome,
      risk_score: docB.risk_score,
      finding_count: docB.findings.length,
    },
    risk_score_delta: delta,
    summary,
    text_diff: { only_in_a: onlyInA, only_in_b: onlyInB, common_count: commonCount },
    finding_diff: {
      only_in_a_types: onlyInATypes,
      only_in_b_types: onlyInBTypes,
      shared_types: sharedTypes,
    },
    metadata_diffs: [],
  };
}

export function ComparePage({
  records,
  apiBaseUrl,
  isLiveMode,
}: {
  records: AnalysisRecord[];
  apiBaseUrl: string;
  isLiveMode: boolean;
}) {
  const [docAId, setDocAId] = useState(records[1]?.document_id ?? records[0]?.document_id ?? '');
  const [docBId, setDocBId] = useState(records[0]?.document_id ?? '');
  const [comparison, setComparison] = useState<DocumentComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);

  const docA = records.find((r) => r.document_id === docAId);
  const docB = records.find((r) => r.document_id === docBId);

  useEffect(() => {
    if (!docA || !docB) {
      setComparison(null);
      return;
    }
    if (isLiveMode && !docA.is_demo && !docB.is_demo) {
      setLoading(true);
      compareDocumentsLive(apiBaseUrl, docA.document_id, docB.document_id)
        .then((res) => setComparison(res))
        .catch(() => setComparison(compareLocally(docA, docB)))
        .finally(() => setLoading(false));
    } else {
      setComparison(compareLocally(docA, docB));
    }
  }, [docAId, docBId, isLiveMode, apiBaseUrl, docA, docB]);

  if (records.length < 2) {
    return (
      <StateBox
        title="Upload at least two documents to compare"
        description="Cross-document verification compares OCR text, visual/textual findings, risk scores, and metadata between two analysed documents."
      />
    );
  }

  const previewA = docA?.page_artifacts[0]?.overlay_url ?? docA?.page_artifacts[0]?.original_url ?? docA?.object_url;
  const previewB = docB?.page_artifacts[0]?.overlay_url ?? docB?.page_artifacts[0]?.original_url ?? docB?.object_url;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Cross-Document Verification
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Compare a reference document against a suspected modified document across OCR text, findings, and metadata. (Note: SegFormer itself runs single-page tampering segmentation, not diffing.)
          </p>
        </div>
        {comparison && (
          <button
            type="button"
            onClick={() => {
              const blob = new Blob([JSON.stringify(comparison, null, 2)], { type: 'application/json' });
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = `comparison_${comparison.doc_a.document_id}_vs_${comparison.doc_b.document_id}.json`;
              a.click();
              URL.revokeObjectURL(url);
            }}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export Comparison JSON
          </button>
        )}
      </div>

      <div className="grid gap-4 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-[1fr_auto_1fr] sm:items-end">
        <div>
          <label htmlFor="compare-doc-a" className="block text-xs font-medium text-slate-700">
            Baseline Document (A)
          </label>
          <select
            id="compare-doc-a"
            value={docAId}
            onChange={(e) => setDocAId(e.target.value)}
            className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            {records.map((r) => (
              <option key={r.document_id} value={r.document_id}>
                {r.filename} ({r.outcome} · {r.risk_score}/100)
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={() => {
            setDocAId(docBId);
            setDocBId(docAId);
          }}
          aria-label="Swap documents"
          className="inline-flex items-center justify-center rounded-md border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
        >
          <ArrowRightLeft className="h-4 w-4" />
        </button>

        <div>
          <label htmlFor="compare-doc-b" className="block text-xs font-medium text-slate-700">
            Comparison Document (B)
          </label>
          <select
            id="compare-doc-b"
            value={docBId}
            onChange={(e) => setDocBId(e.target.value)}
            className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            {records.map((r) => (
              <option key={r.document_id} value={r.document_id}>
                {r.filename} ({r.outcome} · {r.risk_score}/100)
              </option>
            ))}
          </select>
        </div>
      </div>

      {comparison && (
        <>
          <section className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <GitCompareArrows className="h-4 w-4 text-[#1d4ed8]" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Difference Summary {loading && '(updating…)'}
                </h2>
              </div>
              <span
                className={`rounded px-2 py-0.5 font-mono text-xs font-semibold tabular-nums ${
                  comparison.risk_score_delta > 0
                    ? 'bg-red-50 text-red-700'
                    : comparison.risk_score_delta < 0
                      ? 'bg-emerald-50 text-emerald-700'
                      : 'bg-slate-100 text-slate-700'
                }`}
              >
                Risk Δ: {comparison.risk_score_delta >= 0 ? `+${comparison.risk_score_delta}` : comparison.risk_score_delta}
              </span>
            </div>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-700">
              {comparison.summary.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            {[
              { label: 'Baseline (A)', rec: docA, preview: previewA },
              { label: 'Comparison (B)', rec: docB, preview: previewB },
            ].map(
              ({ label, rec, preview }) =>
                rec && (
                  <div key={label} className="rounded-lg border border-slate-200 bg-white p-4">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <div>
                        <span className="text-[11px] font-semibold uppercase text-slate-500">{label}</span>
                        <div className="text-sm font-semibold text-slate-900">{rec.filename}</div>
                      </div>
                      <RiskIndicator level={rec.risk_level} label={`${rec.risk_score}/100`} />
                    </div>
                    {preview ? (
                      <img
                        src={preview}
                        alt={rec.filename}
                        className="mt-3 max-h-72 w-full rounded border border-slate-200 bg-slate-50 object-contain"
                      />
                    ) : (
                      <div className="mt-3 flex h-40 items-center justify-center rounded border border-dashed border-slate-200 text-xs text-slate-400">
                        No rendered preview for demo record
                      </div>
                    )}
                  </div>
                ),
            )}
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
              <h3 className="text-sm font-semibold text-slate-900">
                OCR Text Differences (Common: {comparison.text_diff.common_count})
              </h3>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <div className="font-medium text-slate-700">
                    Only in Baseline ({comparison.text_diff.only_in_a.length})
                  </div>
                  <ul className="mt-1.5 space-y-1 font-mono text-[11px] text-slate-600">
                    {comparison.text_diff.only_in_a.length === 0 ? (
                      <li className="text-slate-400">None</li>
                    ) : (
                      comparison.text_diff.only_in_a.map((t, i) => (
                        <li key={i} className="rounded bg-slate-50 px-2 py-1">- {t}</li>
                      ))
                    )}
                  </ul>
                </div>
                <div>
                  <div className="font-medium text-slate-700">
                    Only in Comparison ({comparison.text_diff.only_in_b.length})
                  </div>
                  <ul className="mt-1.5 space-y-1 font-mono text-[11px] text-amber-800">
                    {comparison.text_diff.only_in_b.length === 0 ? (
                      <li className="text-slate-400">None</li>
                    ) : (
                      comparison.text_diff.only_in_b.map((t, i) => (
                        <li key={i} className="rounded bg-amber-50 px-2 py-1">+ {t}</li>
                      ))
                    )}
                  </ul>
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
              <h3 className="text-sm font-semibold text-slate-900">
                Findings &amp; Metadata Differences
              </h3>
              <div className="mt-3 space-y-2">
                <div>
                  <span className="font-medium text-slate-700">New finding types in B: </span>
                  <span className="font-mono text-red-700">
                    {comparison.finding_diff.only_in_b_types.join(', ') || 'None'}
                  </span>
                </div>
                <div>
                  <span className="font-medium text-slate-700">Only in A: </span>
                  <span className="font-mono text-slate-600">
                    {comparison.finding_diff.only_in_a_types.join(', ') || 'None'}
                  </span>
                </div>
                <div>
                  <span className="font-medium text-slate-700">Metadata differences: </span>
                  {comparison.metadata_diffs.length === 0 ? (
                    <span className="text-slate-500">None</span>
                  ) : (
                    <ul className="mt-1.5 space-y-1 font-mono text-[11px]">
                      {comparison.metadata_diffs.map((m) => (
                        <li key={m.field} className="rounded bg-slate-50 px-2 py-1">
                          <span className="font-semibold">{m.field}:</span> {JSON.stringify(m.doc_a)} →{' '}
                          {JSON.stringify(m.doc_b)}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
