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
          Configure Demo Mode vs. Live Python Forensic Bridge connection.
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
              Connects to the local Python bridge running SegFormer-B0, Textual Forensics, and Evidence Fusion.
            </p>
          </button>
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-900">Backend API Configuration</h2>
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
              <div className="mt-1 font-mono text-[11px]">
                SHA-256: {health.checkpoint_sha256}
              </div>
            </div>
          )}

          {healthError && (
            <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {healthError} — Start the bridge with: <code className="font-mono">.venv/bin/python scripts/local_api_bridge.py</code>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
