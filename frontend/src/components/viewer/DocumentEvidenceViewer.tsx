import React, { useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  EyeOff,
  Filter,
  Info,
  Maximize2,
  Minimize2,
  RotateCcw,
  Scan,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { AnalysisRecord, EvidenceFinding } from '../../types/docutrust';
import { scaleBboxToPercent } from '../../utils/coordinates';
import { SeverityText } from '../ui/RiskIndicator';

function overlayStyle(severity?: string, selected?: boolean): string {
  const ring = selected ? 'ring-2 ring-[#1d4ed8] ring-offset-1 shadow-md' : '';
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
  const containerRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState(100);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const dragOrigin = useRef({ x: 0, y: 0 });

  const [showOverlays, setShowOverlays] = useState(true);
  const [isolateSelected, setIsolateSelected] = useState(false);
  const [layerMode, setLayerMode] = useState<'original' | 'overlay' | 'heatmap' | 'mask'>('original');
  const [overlayOpacity, setOverlayOpacity] = useState(75);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const totalPages = Math.max(1, record.page_artifacts.length);
  const currentArtifact =
    record.page_artifacts.find((p) => p.page === page) ??
    record.page_artifacts[0] ?? { page: 1, width_px: 1200, height_px: 1600 };

  const allPageFindings: Array<EvidenceFinding & { module: string }> = record.findings.filter(
    (f) => f.page === null || f.page === page,
  );
  const spatialFindings = record.findings.filter(
    (f) => (f.page ?? 1) === page && Array.isArray(f.bbox),
  );
  const visibleBoxes =
    isolateSelected && selectedEvidenceId
      ? spatialFindings.filter((f) => f.evidence_id === selectedEvidenceId)
      : spatialFindings;

  const selectedFinding =
    record.findings.find((f) => f.evidence_id === selectedEvidenceId) ??
    allPageFindings[0] ??
    null;

  const baseImageSrc = currentArtifact.original_url ?? record.object_url;
  const layerImageSrc =
    layerMode === 'overlay'
      ? currentArtifact.overlay_url
      : layerMode === 'heatmap'
        ? currentArtifact.heatmap_url
        : layerMode === 'mask'
          ? currentArtifact.binary_mask_url
          : undefined;

  const stepRegion = (dir: -1 | 1) => {
    if (spatialFindings.length === 0) return;
    const idx = spatialFindings.findIndex((f) => f.evidence_id === selectedFinding?.evidence_id);
    const nextIdx =
      idx === -1 ? 0 : (idx + dir + spatialFindings.length) % spatialFindings.length;
    onSelectEvidence(spatialFindings[nextIdx].evidence_id);
  };

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      await containerRef.current.requestFullscreen?.();
      setIsFullscreen(true);
    } else {
      await document.exitFullscreen?.();
      setIsFullscreen(false);
    }
  };

  const handleDownloadImage = () => {
    const src = layerImageSrc ?? baseImageSrc;
    if (!src) return;
    const a = document.createElement('a');
    a.href = src;
    a.download = `${record.document_id}_page_${page}_${layerMode}.png`;
    a.click();
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('button')) return;
    setDragging(true);
    dragOrigin.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!dragging) return;
    setPan({ x: e.clientX - dragOrigin.current.x, y: e.clientY - dragOrigin.current.y });
  };

  const resetView = () => {
    setZoom(100);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div ref={containerRef} className={`grid gap-5 lg:grid-cols-3 ${isFullscreen ? 'bg-[#f4f6f9] p-4' : ''}`}>
      <div className="rounded-lg border border-slate-200 bg-white lg:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-2.5">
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
              Page {page} / {totalPages}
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
            <span className="hidden font-mono text-[11px] text-slate-400 sm:inline">
              {currentArtifact.width_px}×{currentArtifact.height_px} px
            </span>
          </div>

          {(currentArtifact.overlay_url || currentArtifact.heatmap_url || currentArtifact.binary_mask_url) && (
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

          <div className="flex flex-wrap items-center gap-1.5">
            {layerMode !== 'original' && layerImageSrc && (
              <label className="flex items-center gap-1.5 text-[11px] text-slate-600">
                <span>Opacity</span>
                <input
                  type="range"
                  min={10}
                  max={100}
                  value={overlayOpacity}
                  onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                  className="h-1.5 w-16 accent-[#1d4ed8]"
                />
              </label>
            )}
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(50, z - 20))}
              aria-label="Zoom out"
              className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
            >
              <ZoomOut className="h-4 w-4" />
            </button>
            <span className="w-11 text-center font-mono text-xs text-slate-700 tabular-nums">{zoom}%</span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(240, z + 20))}
              aria-label="Zoom in"
              className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
            >
              <ZoomIn className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => {
                setZoom(100);
                setPan({ x: 0, y: 0 });
              }}
              title="Fit to screen"
              aria-label="Fit to screen"
              className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
            >
              <Scan className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={resetView}
              title="Reset zoom & pan"
              aria-label="Reset zoom"
              className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => setShowOverlays((s) => !s)}
              className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              {showOverlays ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              {showOverlays ? 'Boxes' : 'Hidden'}
            </button>
            <button
              type="button"
              onClick={() => setIsolateSelected((v) => !v)}
              title="Isolate selected bounding box"
              className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-xs font-medium ${
                isolateSelected
                  ? 'border-[#1d4ed8] bg-blue-50 text-[#1d4ed8]'
                  : 'border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Filter className="h-3.5 w-3.5" />
              Isolate
            </button>
            {(layerImageSrc || baseImageSrc) && (
              <button
                type="button"
                onClick={handleDownloadImage}
                title="Download current view"
                aria-label="Download annotated image"
                className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
              >
                <Download className="h-4 w-4" />
              </button>
            )}
            <button
              type="button"
              onClick={toggleFullscreen}
              title="Toggle fullscreen"
              aria-label="Toggle fullscreen"
              className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
            >
              {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {spatialFindings.length > 0 && (
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/70 px-4 py-1.5 text-xs">
            <span className="text-slate-600">
              {spatialFindings.length} spatial region(s) on page {page} (drag canvas to pan)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => stepRegion(-1)}
                className="rounded border border-slate-200 bg-white px-2 py-0.5 text-slate-700 hover:bg-slate-50"
              >
                Prev Region
              </button>
              <button
                type="button"
                onClick={() => stepRegion(1)}
                className="rounded border border-slate-200 bg-white px-2 py-0.5 text-slate-700 hover:bg-slate-50"
              >
                Next Region
              </button>
            </div>
          </div>
        )}

        <div
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={() => setDragging(false)}
          onMouseLeave={() => setDragging(false)}
          className={`dt-scroll max-h-[660px] select-none overflow-auto bg-[#f4f6f9] p-6 ${
            dragging ? 'cursor-grabbing' : 'cursor-grab'
          }`}
        >
          <div
            className="relative mx-auto border border-slate-300 bg-white shadow-sm"
            style={{
              width: `${(540 * zoom) / 100}px`,
              aspectRatio: `${currentArtifact.width_px} / ${currentArtifact.height_px}`,
              transform: `translate(${pan.x}px, ${pan.y}px)`,
            }}
          >
            {baseImageSrc ? (
              <img
                src={baseImageSrc}
                alt={`${record.filename} page ${page}`}
                draggable={false}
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

            {layerImageSrc && (
              <img
                src={layerImageSrc}
                alt={`${layerMode} layer`}
                draggable={false}
                style={{ opacity: overlayOpacity / 100 }}
                className="pointer-events-none absolute inset-0 h-full w-full object-contain"
              />
            )}

            {showOverlays &&
              visibleBoxes.map((f) => {
                const box = scaleBboxToPercent(f.bbox!, currentArtifact.width_px, currentArtifact.height_px);
                const isSelected = selectedFinding?.evidence_id === f.evidence_id;
                return (
                  <button
                    key={f.evidence_id}
                    type="button"
                    onClick={() => onSelectEvidence(f.evidence_id)}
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
                    <span
                      className={`absolute -top-5 left-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-medium text-white ${
                        isSelected ? 'bg-[#1d4ed8]' : 'bg-slate-900/90'
                      }`}
                    >
                      {f.evidence_id}
                    </span>
                  </button>
                );
              })}
          </div>
        </div>
      </div>

      <aside className="flex flex-col gap-4">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
            <h2 className="font-[family-name:var(--font-display)] text-sm font-semibold text-slate-900">
              Evidence Items ({record.findings.length})
            </h2>
            <span className="text-[11px] text-slate-500">Click to inspect</span>
          </div>

          {record.findings.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">No evidence items detected on this document.</p>
          ) : (
            <ul className="dt-scroll mt-3 max-h-56 space-y-1.5 overflow-y-auto">
              {record.findings.map((f) => {
                const active = selectedFinding?.evidence_id === f.evidence_id;
                return (
                  <li key={`${f.module}-${f.evidence_id}`}>
                    <button
                      type="button"
                      onClick={() => {
                        if (f.page && f.page !== page) onPageChange(f.page);
                        onSelectEvidence(f.evidence_id);
                      }}
                      className={`flex w-full items-center justify-between rounded-md border px-3 py-2 text-left text-xs transition-colors ${
                        active
                          ? 'border-[#1d4ed8] bg-blue-50/70'
                          : 'border-slate-200 bg-white hover:bg-slate-50'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono font-semibold text-slate-900">{f.evidence_id}</span>
                          <span className="truncate text-slate-600">{f.type}</span>
                        </div>
                        <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                          {f.module} · {f.page ? `Page ${f.page}` : 'Document-level'}
                        </div>
                      </div>
                      <span className="ml-2 shrink-0 font-mono font-semibold text-slate-800 tabular-nums">
                        {Math.round(f.confidence * 100)}%
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {selectedFinding && (
          <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
              <div>
                <span className="font-mono text-sm font-bold text-slate-900">
                  {selectedFinding.evidence_id}
                </span>
                <span className="ml-2 text-slate-500">Detailed Report</span>
              </div>
              <SeverityText severity={selectedFinding.severity} />
            </div>

            <dl className="mt-3 grid grid-cols-2 gap-2.5 border-b border-slate-100 pb-3">
              <div>
                <dt className="text-slate-500">Module</dt>
                <dd className="font-mono font-medium text-slate-900">{selectedFinding.module}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Type</dt>
                <dd className="font-mono font-medium text-slate-900">{selectedFinding.type}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Mean Prob / Conf</dt>
                <dd className="font-mono font-semibold text-slate-900 tabular-nums">
                  {Math.round(selectedFinding.confidence * 100)}%
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Max Probability</dt>
                <dd className="font-mono font-semibold text-slate-900 tabular-nums">
                  {selectedFinding.max_probability !== undefined
                    ? `${Math.round(selectedFinding.max_probability * 100)}%`
                    : '—'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Region Area</dt>
                <dd className="font-mono text-slate-800 tabular-nums">
                  {selectedFinding.area_percentage !== undefined
                    ? `${selectedFinding.area_percentage.toFixed(2)}%`
                    : '—'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Location</dt>
                <dd className="font-mono text-slate-800">
                  {selectedFinding.page ? `Page ${selectedFinding.page}` : 'Document-level'}
                </dd>
              </div>
              <div className="col-span-2">
                <dt className="text-slate-500">Bounding Box (original px)</dt>
                <dd className="font-mono text-slate-800 tabular-nums">
                  {selectedFinding.bbox ? `[${selectedFinding.bbox.join(', ')}]` : 'Non-spatial'}
                </dd>
              </div>
            </dl>

            <div className="mt-4 space-y-3">
              <div className="space-y-2 rounded-md border border-slate-200 border-l-4 border-l-[#1d4ed8] bg-slate-50/70 p-3.5 text-slate-800">
                <div className="font-[family-name:var(--font-display)] text-xs font-semibold uppercase tracking-wide text-[#1d4ed8]">
                  Detailed Explanation
                </div>
                {(record.explanations[selectedFinding.evidence_id] ?? selectedFinding.description)
                  .split(/\n\s*\n/)
                  .map((para, idx) => (
                    <p key={idx} className="text-[13.5px] leading-[1.65] text-slate-700">
                      {para}
                    </p>
                  ))}
              </div>

              {selectedFinding.limitations && (
                <div className="flex items-start gap-2 rounded-md bg-slate-50 p-3 text-xs leading-relaxed text-slate-600">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                  <span>{selectedFinding.limitations}</span>
                </div>
              )}
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
