import { AnalysisRecord, AuditEvent, Investigation, InvestigationStatus, ReviewerNote } from '../types/docutrust';

export interface HealthResponse {
  status: string;
  model: string;
  model_version: string;
  device: string;
  checkpoint_sha256: string;
  ocr_available: boolean;
  metadata_available: boolean;
  financial_available?: boolean;
}

export class BackendUnsupportedError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'BackendUnsupportedError';
  }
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
  const resp = await fetch(url, { method: 'POST', body: formData });
  if (!resp.ok) {
    const detail = await resp.text();
    throw new Error(detail || `Analysis request failed (${resp.status})`);
  }
  return resp.json();
}

export interface DocumentComparisonResult {
  doc_a: { document_id: string; filename: string; outcome: string; risk_score: number; finding_count: number };
  doc_b: { document_id: string; filename: string; outcome: string; risk_score: number; finding_count: number };
  risk_score_delta: number;
  summary: string[];
  text_diff: { only_in_a: string[]; only_in_b: string[]; common_count: number };
  finding_diff: { only_in_a_types: string[]; only_in_b_types: string[]; shared_types: string[] };
  metadata_diffs: Array<{ field: string; doc_a: unknown; doc_b: unknown }>;
}

export async function compareDocumentsLive(
  baseUrl: string,
  docAId: string,
  docBId: string,
): Promise<DocumentComparisonResult> {
  const url = `${baseUrl.replace(/\/$/, '')}/api/v1/compare`;
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ doc_a_id: docAId, doc_b_id: docBId }),
  });
  if (!resp.ok) {
    const detail = await resp.text();
    throw new Error(detail || `Comparison failed (${resp.status})`);
  }
  return resp.json();
}

async function callOptionalEndpoint<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  if (resp.status === 404 || resp.status === 405 || resp.status === 501) {
    throw new BackendUnsupportedError(
      `Backend endpoint ${url} is not implemented (${resp.status}).`,
    );
  }
  if (!resp.ok) {
    throw new Error(`Request failed (${resp.status})`);
  }
  return resp.json();
}

export function listInvestigationsLive(baseUrl: string): Promise<Investigation[]> {
  return callOptionalEndpoint(`${baseUrl.replace(/\/$/, '')}/api/investigations`);
}

export function createInvestigationLive(
  baseUrl: string,
  payload: { title: string; description: string; assigned_reviewer: string; document_ids: string[] },
): Promise<Investigation> {
  return callOptionalEndpoint(`${baseUrl.replace(/\/$/, '')}/api/investigations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function updateInvestigationLive(
  baseUrl: string,
  id: string,
  patch: Partial<{ status: InvestigationStatus; assigned_reviewer: string; document_ids: string[] }>,
): Promise<Investigation> {
  return callOptionalEndpoint(`${baseUrl.replace(/\/$/, '')}/api/investigations/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
}

export function addInvestigationNoteLive(
  baseUrl: string,
  id: string,
  payload: { author: string; content: string },
): Promise<ReviewerNote> {
  return callOptionalEndpoint(`${baseUrl.replace(/\/$/, '')}/api/investigations/${id}/notes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function listAuditEventsLive(baseUrl: string): Promise<AuditEvent[]> {
  return callOptionalEndpoint(`${baseUrl.replace(/\/$/, '')}/api/audit`);
}
