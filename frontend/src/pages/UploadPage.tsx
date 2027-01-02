import React, { useRef, useState } from 'react';
import { FileCheck2, Play, UploadCloud } from 'lucide-react';
import { AnalysisRecord } from '../types/docutrust';
import { DEMO_RECORDS } from '../services/demoData';

const ACCEPTED_EXT = ['.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif', '.webp', '.bmp'];
const MAX_BYTES = 25 * 1024 * 1024;

export function UploadPage({
  isLiveMode,
  onStartLiveAnalysis,
  onLaunchDemoCase,
}: {
  isLiveMode: boolean;
  onStartLiveAnalysis: (file: File, options: { dpi: number; threshold: number; device: string }) => void;
  onLaunchDemoCase: (record: AnalysisRecord) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dpi, setDpi] = useState(200);
  const [threshold, setThreshold] = useState(0.5);
  const [device, setDevice] = useState('auto');

  const validateAndSelect = (candidate: File | null) => {
    setError(null);
    if (!candidate) return;
    const lower = candidate.name.toLowerCase();
    if (!ACCEPTED_EXT.some((ext) => lower.endsWith(ext))) {
      setError(`Unsupported file type. Allowed: ${ACCEPTED_EXT.join(', ')}`);
      setFile(null);
      return;
    }
    if (candidate.size === 0) {
      setError('Selected file is empty (0 bytes).');
      setFile(null);
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setError('File exceeds 25 MB limit.');
      setFile(null);
      return;
    }
    setFile(candidate);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a document image or PDF first.');
      return;
    }
    onStartLiveAnalysis(file, { dpi, threshold, device });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analyse Document</h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload a PDF or image to run Visual Forensics (SegFormer-B0), OCR &amp; Textual Forensics, and Evidence Fusion.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid gap-6 lg:grid-cols-3" aria-label="Document upload form">
        <div className="space-y-4 rounded-lg border border-slate-200 bg-white p-6 lg:col-span-2">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              validateAndSelect(e.dataTransfer.files?.[0] ?? null);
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
              Drag and drop a document here, or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Supports PDF, PNG, JPEG, TIFF, WEBP, BMP up to 25 MB
            </p>
            <input
              ref={inputRef}
              id="document-upload-input"
              name="file"
              type="file"
              accept={ACCEPTED_EXT.join(',')}
              className="sr-only"
              onChange={(e) => validateAndSelect(e.target.files?.[0] ?? null)}
            />
          </div>

          {file && (
            <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-xs">
              <div className="flex items-center gap-2.5">
                <FileCheck2 className="h-4 w-4 text-teal-700" aria-hidden="true" />
                <span className="font-medium text-slate-900">{file.name}</span>
              </div>
              <span className="font-mono text-slate-500 tabular-nums">
                {(file.size / 1024).toFixed(1)} KB
              </span>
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
                : 'Demo Mode active — switch to Live Backend in Settings to run local SegFormer.'}
            </span>
            <button
              type="submit"
              className="rounded-md bg-[#1d4ed8] px-4 py-2 text-xs font-medium text-white hover:bg-[#1e40af]"
            >
              Run Forensic Analysis
            </button>
          </div>
        </div>

        <aside className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Quick-Launch Sample Cases</h2>
          <p className="mt-1 text-xs text-slate-600">
            Inspect pre-built forensic scenarios without uploading a file.
          </p>
          <div className="mt-4 space-y-2.5">
            {DEMO_RECORDS.map((rec) => (
              <button
                key={rec.document_id}
                type="button"
                onClick={() => onLaunchDemoCase(rec)}
                className="flex w-full items-center justify-between rounded-md border border-slate-200 px-3 py-2.5 text-left hover:border-[#1d4ed8] hover:bg-blue-50/40"
              >
                <div className="min-w-0">
                  <div className="truncate text-xs font-medium text-slate-900">{rec.filename}</div>
                  <div className="font-mono text-[11px] text-slate-500">
                    {rec.outcome} · {rec.findings.length} finding(s)
                  </div>
                </div>
                <Play className="h-3.5 w-3.5 shrink-0 text-[#1d4ed8]" aria-hidden="true" />
              </button>
            ))}
          </div>
        </aside>
      </form>
    </div>
  );
}
