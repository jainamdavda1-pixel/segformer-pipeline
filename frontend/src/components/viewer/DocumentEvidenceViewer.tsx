import { useState } from 'react';
import { ChevronLeft, ChevronRight, Eye, EyeOff, RotateCcw, ZoomIn, ZoomOut } from 'lucide-react';
import { AnalysisRecord, EvidenceFinding } from '../../types/docutrust';
import { scaleBboxToPercent } from '../../utils/coordinates';

function overlayStyle(severity?: string, selected?: boolean): string {
  const ring = selected ? 'ring-2 ring-[#1d4ed8] ring-offset-1' : '';
  switch (severity) {
    case 'critical':
      return `border-red-600 bg-red-500/15 ${ring}`;
    case 'high':
      return `border-red-500 bg-red-500/12 ${ring}`;
    case 'medium':
      return `border-amber-500 bg-amber-500/14 ${ring}`;
    case 'low':
      return `border-teal-600 bg-teal-500/12 ${ring}`;
    default:
      return `border-blue-500 bg-blue-500/10 ${ring}`;
  }
}

export function DocumentEvidenceViewer({
  record,
  page,
  onPageChange,
  selectedEvidenceId,
  onSelectEvidence,
}: {
  record: AnalysisRecord;
  page: number;
  onPageChange: (p: number) => void;
  selectedEvidenceId: string | null;
  onSelectEvidence: (id: string | null) => void;
}) {
  const [zoom, setZoom] = useState(100);
  const [showOverlays, setShowOverlays] = useState(true);
  const [layerMode, setLayerMode] = useState<'original' | 'overlay' | 'heatmap' | 'mask'>('original');

  const totalPages = Math.max(1, record.page_artifacts.length);
  const currentArtifact =
    record.page_artifacts.find((p) => p.page === page) ?? record.page_artifacts[0] ?? { page: 1, width_px: 1200, height_px: 1600 };

  const pageFindings: EvidenceFinding[] = record.findings.filter(
    (f) => (f.page ?? 1) === page && Array.isArray(f.bbox),
  );

  const imageSrc =
    layerMode === 'overlay' && currentArtifact.overlay_url
      ? currentArtifact.overlay_url
      : layerMode === 'heatmap' && currentArtifact.heatmap_url
        ? currentArtifact.heatmap_url
        : layerMode === 'mask' && currentArtifact.binary_mask_url
          ? currentArtifact.binary_mask_url
          : currentArtifact.original_url ?? record.object_url;

  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-2.5">
        <div className="flex items-center gap-2" role="group" aria-label="Page navigation">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            aria-label="Previous page"
            className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="font-mono text-xs text-slate-700 tabular-nums">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            aria-label="Next page"
            className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        {(currentArtifact.overlay_url || currentArtifact.heatmap_url) && (
          <div className="flex items-center gap-1 rounded-md border border-slate-200 p-0.5 text-xs">
            {(['original', 'overlay', 'heatmap', 'mask'] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setLayerMode(m)}
                className={`rounded px-2 py-1 capitalize ${
                  layerMode === m ? 'bg-[#1d4ed8] text-white' : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        )}

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(50, z - 15))}
            aria-label="Zoom out"
            className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <span className="w-12 text-center font-mono text-xs text-slate-700 tabular-nums">{zoom}%</span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(160, z + 15))}
            aria-label="Zoom in"
            className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setZoom(100)}
            aria-label="Reset zoom"
            className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setShowOverlays((s) => !s)}
            className="ml-1 inline-flex items-center gap-1.5 rounded border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {showOverlays ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            {showOverlays ? 'Overlays On' : 'Overlays Off'}
          </button>
        </div>
      </div>

      <div className="dt-scroll max-h-[640px] overflow-auto bg-[#f4f6f9] p-6">
        <div
          className="relative mx-auto border border-slate-300 bg-white shadow-sm"
          style={{
            width: `${(560 * zoom) / 100}px`,
            aspectRatio: `${currentArtifact.width_px} / ${currentArtifact.height_px}`,
          }}
        >
          {imageSrc ? (
            <img
              src={imageSrc}
              alt={`${record.filename} page ${page}`}
              className="h-full w-full object-contain"
            />
          ) : (
            <div className="flex h-full flex-col justify-between p-8 text-xs text-slate-700">
              <div>
                <div className="flex justify-between border-b border-slate-200 pb-3">
                  <span className="font-semibold text-slate-900">ACME SUPPLIES LTD</span>
                  <span className="font-mono text-slate-500">{record.document_id}</span>
                </div>
                <div className="mt-6 space-y-2 text-slate-600">
                  <p>Simulated Document Preview — Page {page}</p>
                  <p className="font-mono text-[11px] text-slate-400">
                    Dimensions: {currentArtifact.width_px} × {currentArtifact.height_px} px
                  </p>
                </div>
              </div>
              <div className="border-t border-slate-200 pt-3 text-right font-mono text-slate-800">
                Sample Demo Document Sheet
              </div>
            </div>
          )}

          {showOverlays &&
            pageFindings.map((f) => {
              const box = scaleBboxToPercent(f.bbox!, currentArtifact.width_px, currentArtifact.height_px);
              const isSelected = selectedEvidenceId === f.evidence_id;
              return (
                <button
                  key={f.evidence_id}
                  type="button"
                  onClick={() => onSelectEvidence(isSelected ? null : f.evidence_id)}
                  title={`${f.evidence_id}: ${f.type} (${Math.round(f.confidence * 100)}%)`}
                  style={{
                    left: `${box.left}%`,
                    top: `${box.top}%`,
                    width: `${box.width}%`,
                    height: `${box.height}%`,
                  }}
                  className={`absolute border-2 transition-all focus-visible:outline-none ${overlayStyle(
                    f.severity,
                    isSelected,
                  )}`}
                >
                  <span className="absolute -top-5 left-0 rounded bg-slate-900 px-1.5 py-0.5 font-mono text-[10px] font-medium text-white">
                    {f.evidence_id}
                  </span>
                </button>
              );
            })}
        </div>
      </div>
    </div>
  );
}
