import { AnalysisRecord } from '../types/docutrust';

export interface HealthResponse {
  status: string;
  model: string;
  model_version: string;
  device: string;
  checkpoint_sha256: string;
  ocr_available: boolean;
  metadata_available: boolean;
}

export async function checkBackendHealth(baseUrl: string): Promise<HealthResponse> {
  const url = `${baseUrl.replace(/\/$/, '')}/api/health`;
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Health check failed (${resp.status})`);
  }
  return resp.json();
}

export async function analyzeDocumentLive(
  baseUrl: string,
  file: File,
  options: { dpi?: number; threshold?: number; device?: string } = {},
): Promise<AnalysisRecord> {
  const formData = new FormData();
  formData.append('file', file);
  if (options.dpi) formData.append('dpi', String(options.dpi));
  if (options.threshold !== undefined) formData.append('threshold', String(options.threshold));
  if (options.device) formData.append('device', options.device);

  const url = `${baseUrl.replace(/\/$/, '')}/api/analyze`;
  const resp = await fetch(url, {
    method: 'POST',
    body: formData,
  });
  if (!resp.ok) {
    const detail = await resp.text();
    throw new Error(detail || `Analysis request failed (${resp.status})`);
  }
  return resp.json();
}
