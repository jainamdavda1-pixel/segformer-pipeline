import React, { useRef, useState } from 'react';
import { FileCheck2, Trash2, UploadCloud } from 'lucide-react';

const ACCEPTED_EXT = ['.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif', '.webp', '.bmp'];
const MAX_BYTES = 25 * 1024 * 1024;

export function UploadPage({
  isLiveMode,
  onStartLiveAnalysis,
}: {
  isLiveMode: boolean;
  onStartLiveAnalysis: (files: File[], options: { dpi: number; threshold: number; device: string }) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dpi, setDpi] = useState(200);
  const [threshold, setThreshold] = useState(0.5);
  const [device, setDevice] = useState('auto');

  const validateAndAdd = (candidates: FileList | File[] | null) => {
    setError(null);
    if (!candidates || candidates.length === 0) return;

    const valid: File[] = [];
    const rejected: string[] = [];

    for (const candidate of Array.from(candidates)) {
      const lower = candidate.name.toLowerCase();
      if (!ACCEPTED_EXT.some((ext) => lower.endsWith(ext))) {
        rejected.push(`${candidate.name} (unsupported type)`);
        continue;
      }
      if (candidate.size === 0) {
        rejected.push(`${candidate.name} (empty file)`);
        continue;
      }
      if (candidate.size > MAX_BYTES) {
        rejected.push(`${candidate.name} (exceeds 25 MB)`);
        continue;
      }
      valid.push(candidate);
    }

    if (valid.length > 0) {
      setFiles((prev) => {
        const seen = new Set(prev.map((f) => `${f.name}:${f.size}:${f.lastModified}`));
        const deduped = valid.filter((f) => !seen.has(`${f.name}:${f.size}:${f.lastModified}`));
        return [...prev, ...deduped];
      });
    }
    if (rejected.length > 0) {
      setError(`Skipped ${rejected.length} file(s): ${rejected.join(', ')}`);
    }
  };

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (files.length === 0) {
      setError('Please select at least one document image or PDF.');
      return;
    }
    onStartLiveAnalysis(files, { dpi, threshold, device });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analyse Documents</h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload one or more PDFs/images to run Visual Forensics (SegFormer-B0), OCR &amp; Textual Forensics, Metadata Forensics, and Evidence Fusion.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="max-w-3xl" aria-label="Document upload form">
        <div className="space-y-4 rounded-lg border border-slate-200 bg-white p-6">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              validateAndAdd(e.dataTransfer.files);
            }}
            onClick={() => inputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click();
            }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50/70 px-6 py-12 text-center hover:border-[#1d4ed8] hover:bg-blue-50/30"
          >
            <UploadCloud className="h-9 w-9 text-[#1d4ed8]" aria-hidden="true" />
            <p className="mt-3 text-sm font-medium text-slate-900">
              Drag and drop documents here, or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Select multiple files at once · Supports PDF, PNG, JPEG, TIFF, WEBP, BMP up to 25 MB each
            </p>
            <input
              ref={inputRef}
              id="document-upload-input"
              name="files"
              type="file"
              multiple
              accept={ACCEPTED_EXT.join(',')}
              className="sr-only"
              onChange={(e) => {
                validateAndAdd(e.target.files);
                e.target.value = '';
              }}
            />
          </div>

          {files.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-700">
                  Queued Documents ({files.length})
                </span>
                <button
                  type="button"
                  onClick={() => setFiles([])}
                  className="text-slate-500 hover:text-red-700"
                >
                  Clear all
                </button>
              </div>
              <ul className="dt-scroll max-h-48 space-y-1.5 overflow-y-auto">
                {files.map((f, idx) => (
                  <li
                    key={`${f.name}-${f.size}-${f.lastModified}`}
                    className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <FileCheck2 className="h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                      <span className="truncate font-medium text-slate-900">{f.name}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-3">
                      <span className="font-mono text-slate-500 tabular-nums">
                        {(f.size / 1024).toFixed(1)} KB
                      </span>
                      <button
                        type="button"
                        onClick={() => removeFile(idx)}
                        aria-label={`Remove ${f.name}`}
                        className="rounded p-0.5 text-slate-400 hover:bg-slate-200 hover:text-red-700"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {error && (
            <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
              {error}
            </div>
          )}

          <div className="grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-3">
            <div>
              <label htmlFor="dpi-input" className="block text-xs font-medium text-slate-700">
                PDF Render DPI
              </label>
              <input
                id="dpi-input"
                name="dpi"
                type="number"
                min={72}
                max={400}
                value={dpi}
                onChange={(e) => setDpi(Number(e.target.value) || 200)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
              />
            </div>
            <div>
              <label htmlFor="threshold-input" className="block text-xs font-medium text-slate-700">
                Mask Threshold (0–1)
              </label>
              <input
                id="threshold-input"
                name="threshold"
                type="number"
                step="0.05"
                min={0.05}
                max={0.95}
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value) || 0.5)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
              />
            </div>
            <div>
              <label htmlFor="device-select" className="block text-xs font-medium text-slate-700">
                Compute Device
              </label>
              <select
                id="device-select"
                name="device"
                value={device}
                onChange={(e) => setDevice(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs"
              >
                <option value="auto">Auto (CUDA → MPS → CPU)</option>
                <option value="mps">Apple MPS</option>
                <option value="cpu">CPU</option>
              </select>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-slate-500">
              {isLiveMode
                ? 'Connected to live Python forensic bridge.'
                : 'Demo Mode active — switch to Live Backend in Settings to run local models.'}
            </span>
            <button
              type="submit"
              className="rounded-md bg-[#1d4ed8] px-4 py-2 text-xs font-medium text-white hover:bg-[#1e40af]"
            >
              {files.length > 1 ? `Analyse ${files.length} Documents` : 'Run Forensic Analysis'}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
