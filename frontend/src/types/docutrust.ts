export type PageId =
  | 'dashboard'
  | 'upload'
  | 'investigations'
  | 'history'
  | 'explorer'
  | 'compare'
  | 'reports'
  | 'reviews'
  | 'settings'
  | 'progress'
  | 'results';

export type RiskLevel = 'low' | 'medium' | 'high' | 'critical' | 'info';
export type SeverityLevel = 'info' | 'low' | 'medium' | 'high' | 'critical';
export type ModuleStatus = 'success' | 'partial' | 'failed' | 'unsupported' | 'missing' | 'invalid_output';
export type FusionOutcome = 'likely_genuine' | 'likely_manipulated' | 'inconclusive';
export type InvestigationStatus = 'Created' | 'Pending' | 'Under Review' | 'Completed' | 'Archived';

export interface EvidenceFinding {
  evidence_id: string;
  type: string;
  description: string;
  page: number | null;
  bbox: [number, number, number, number] | null;
  confidence: number;
  severity?: SeverityLevel;
  source?: string;
  limitations?: string;
  max_probability?: number;
  area_percentage?: number;
}

export interface ModuleOutput {
  module: 'visual_forensics' | 'text_forensics' | 'metadata_forensics' | 'financial_forensics';
  status: ModuleStatus;
  document_id: string;
  module_version: string;
  findings: EvidenceFinding[];
  errors: Array<{ code?: string; message: string; page?: number | null }>;
  extracted_text?: Array<{
    text: string;
    normalised_text?: string;
    bbox: [number, number, number, number];
    ocr_confidence: number | null;
    page: number;
  }>;
  extracted_financial_fields?: Array<{
    field: string;
    value: string;
    page: number;
    bbox: [number, number, number, number] | null;
    raw_text: string;
    currency: string | null;
  }>;
  summary?: {
    fields_detected?: number;
    anomalies_detected?: number;
    calculated_total?: string | null;
    declared_total?: string | null;
  };
  model?: {
    name?: string;
    version?: string;
    is_trained_model?: boolean;
    threshold?: number;
    device?: string;
  };
  assessment?: string;
  details?: Record<string, unknown>;
}

export interface PageVisualArtifact {
  page: number;
  width_px: number;
  height_px: number;
  original_url?: string;
  heatmap_url?: string;
  overlay_url?: string;
  binary_mask_url?: string;
}

export interface AnalysisRecord {
  document_id: string;
  filename: string;
  file_type: 'pdf' | 'image';
  sha256?: string;
  analyzed_at: string;
  is_demo: boolean;
  outcome: FusionOutcome;
  reason: string;
  risk_score: number;
  risk_level: RiskLevel;
  total_score: number;
  module_scores: Record<string, number>;
  module_status: Record<string, ModuleStatus>;
  explanation_path: string;
  explanations: Record<string, string>;
  llm_failures: string[];
  report_markdown: string;
  findings: Array<EvidenceFinding & { module: string; effect?: string; strength?: number }>;
  visual_module?: ModuleOutput;
  textual_module?: ModuleOutput;
  financial_module?: ModuleOutput;
  metadata_module?: ModuleOutput;
  page_artifacts: PageVisualArtifact[];
  security_assessment?: SecurityAssessment;
  object_url?: string;
  investigation_id?: string;
  assigned_reviewer?: string;
}

export type SecurityStatus = 'safe' | 'suspicious' | 'high_risk' | 'blocked' | 'not_assessed';

export interface SecurityFinding {
  detected: boolean;
  threat_category: string;
  severity: string;
  location: string;
  reason: string;
  risk_score: number;
  recommended_action: string;
  snippet?: string;
  page?: number | null;
}

export interface SecurityHumanExplanation {
  attack_index: number;
  title: string;
  severity: string;
  page?: number | null;
  location: string;
  plain_explanation: string;
}

export interface SecurityAssessment {
  status: SecurityStatus;
  injection_detected: boolean;
  highest_severity: string;
  risk_score: number;
  threat_categories: string[];
  finding_count: number;
  findings: SecurityFinding[];
  active_content_markers: string[];
  hidden_text_pages: number[];
  actions_taken: string[];
  output_validation_status: string;
  verdict_integrity_preserved: boolean;
  human_summary?: string;
  human_explanations?: SecurityHumanExplanation[];
  explanation_source?: string;
  limitations: string;
  assessed_at?: string;
}

export interface ReviewerNote {
  note_id: string;
  target_id: string;
  author: string;
  role: string;
  content: string;
  created_at: string;
  updated_at?: string;
}

export interface AuditEvent {
  event_id: string;
  event_type:
    | 'Document uploaded'
    | 'Analysis started'
    | 'Analysis completed'
    | 'Analysis failed'
    | 'Report generated'
    | 'Reviewer assigned'
    | 'Reviewer note added'
    | 'Investigation status changed';
  actor: string;
  target_id: string;
  detail: string;
  timestamp: string;
}

export interface Investigation {
  investigation_id: string;
  title: string;
  description: string;
  created_at: string;
  owner: string;
  assigned_reviewer: string;
  document_ids: string[];
  status: InvestigationStatus;
  notes: ReviewerNote[];
  activity: AuditEvent[];
}

export interface AppSettings {
  mode: 'demo' | 'live';
  apiBaseUrl: string;
  defaultThreshold: number;
  defaultDpi: number;
  defaultDevice: 'auto' | 'mps' | 'cpu';
}
