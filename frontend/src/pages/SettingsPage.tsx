import { useState } from 'react';
import { CheckCircle2, Server } from 'lucide-react';
import { AppSettings } from '../types/docutrust';
import { checkBackendHealth, HealthResponse } from '../services/api';

export function SettingsPage({
  settings,
  onUpdateSettings,
}: {
  settings: AppSettings;
  onUpdateSettings: (next: AppSettings) => void;
}) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  const testConnection = async () => {
    setChecking(true);
    setHealthError(null);
    try {
      const res = await checkBackendHealth(settings.apiBaseUrl);
      setHealth(res);
    } catch (err) {
      setHealth(null);
      setHealthError(err instanceof Error ? err.message : 'Connection failed');
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-sm text-slate-600">
          Configure Demo Mode vs. Live Backend, inference defaults, and verify system connectivity.
        </p>
      </div>

      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-900">Data Source Mode</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => onUpdateSettings({ ...settings, mode: 'demo' })}
            className={`rounded-lg border p-4 text-left ${
              settings.mode === 'demo'
                ? 'border-[#1d4ed8] bg-blue-50/40'
                : 'border-slate-200 hover:bg-slate-50'
            }`}
          >
            <div className="text-sm font-semibold text-slate-900">Demo Mode</div>
            <p className="mt-1 text-xs text-slate-600">
              Uses built-in sample forensic records without requiring a running Python server.
            </p>
          </button>

          <button
            type="button"
            onClick={() => onUpdateSettings({ ...settings, mode: 'live' })}
            className={`rounded-lg border p-4 text-left ${
              settings.mode === 'live'
                ? 'border-[#1d4ed8] bg-blue-50/40'
                : 'border-slate-200 hover:bg-slate-50'
            }`}
          >
            <div className="text-sm font-semibold text-slate-900">Live Backend Mode</div>
            <p className="mt-1 text-xs text-slate-600">
              Connects to the local FastAPI backend running SegFormer-B0, OCR, Metadata Forensics, and Evidence Fusion.
            </p>
          </button>
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-900">Default Inference Configuration</h2>
        <div className="mt-3 grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="default-threshold" className="block text-xs font-medium text-slate-700">
              Default Threshold
            </label>
            <input
              id="default-threshold"
              type="number"
              step="0.05"
              min={0.05}
              max={0.95}
              value={settings.defaultThreshold}
              onChange={(e) =>
                onUpdateSettings({ ...settings, defaultThreshold: Number(e.target.value) || 0.5 })
              }
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
            />
          </div>
          <div>
            <label htmlFor="default-dpi" className="block text-xs font-medium text-slate-700">
              Default PDF DPI
            </label>
            <input
              id="default-dpi"
              type="number"
              min={72}
              max={400}
              value={settings.defaultDpi}
              onChange={(e) =>
                onUpdateSettings({ ...settings, defaultDpi: Number(e.target.value) || 200 })
              }
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
            />
          </div>
          <div>
            <label htmlFor="default-device" className="block text-xs font-medium text-slate-700">
              Default Device
            </label>
            <select
              id="default-device"
              value={settings.defaultDevice}
              onChange={(e) =>
                onUpdateSettings({
                  ...settings,
                  defaultDevice: e.target.value as AppSettings['defaultDevice'],
                })
              }
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs"
            >
              <option value="auto">Auto (CUDA → MPS → CPU)</option>
              <option value="mps">Apple MPS</option>
              <option value="cpu">CPU</option>
            </select>
          </div>
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-900">Backend API &amp; Model Health</h2>
        <div className="mt-3 space-y-3">
          <div>
            <label htmlFor="api-base-url" className="block text-xs font-medium text-slate-700">
              API Base URL
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="api-base-url"
                type="url"
                value={settings.apiBaseUrl}
                onChange={(e) => onUpdateSettings({ ...settings, apiBaseUrl: e.target.value })}
                className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
              />
              <button
                type="button"
                onClick={testConnection}
                disabled={checking}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#1d4ed8] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1e40af] disabled:opacity-50"
              >
                <Server className="h-3.5 w-3.5" aria-hidden="true" />
                {checking ? 'Checking…' : 'Test /api/health'}
              </button>
            </div>
          </div>

          {health && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              <div className="flex items-center gap-1.5 font-semibold">
                <CheckCircle2 className="h-4 w-4" />
                Connected: {health.model} ({health.model_version}) on {health.device}
              </div>
              <div className="mt-1 grid gap-1 font-mono text-[11px] sm:grid-cols-2">
                <div>OCR Engine: {health.ocr_available ? 'Available' : 'Unavailable'}</div>
                <div>Financial Module: {health.financial_available !== false ? 'Available' : 'Unavailable'}</div>
                <div>Metadata Module: {health.metadata_available ? 'Available' : 'Unavailable'}</div>
                <div className="sm:col-span-2">SHA-256: {health.checkpoint_sha256}</div>
              </div>
            </div>
          )}

          {healthError && (
            <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {healthError} — Start backend with:{' '}
              <code className="font-mono">.venv/bin/uvicorn backend.app.main:app --port 8000</code>
            </div>
          )}
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-5 text-xs text-slate-600">
        <h2 className="text-sm font-semibold text-slate-900">Application Information</h2>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          <div>Platform: DocuTrust Visual &amp; Evidence Forensics</div>
          <div>LLM Endpoint: Local Ollama (rule-based fallback)</div>
          <div>Storage: Local filesystem (`storage/uploads`, `storage/artifacts`)</div>
          <div>Status: Research Prototype (advisory triage only)</div>
        </div>
      </section>
    </div>
  );
}
