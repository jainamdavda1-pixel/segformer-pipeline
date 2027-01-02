export type PageId =
  | 'dashboard'
  | 'upload'
  | 'progress'
  | 'results'
  | 'history'
  | 'reports'
  | 'settings';

export type RiskLevel = 'low' | 'medium' | 'high' | 'critical' | 'info';
export type SeverityLevel = 'info' | 'low' | 'medium' | 'high' | 'critical';
export type ModuleStatus = 'success' | 'partial' | 'failed' | 'unsupported' | 'missing' | 'invalid_output';
export type FusionOutcome = 'likely_genuine' | 'likely_manipulated' | 'inconclusive';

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
  module: 'visual_forensics' | 'text_forensics' | 'metadata_forensics';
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
  model?: {
    name?: string;
    version?: string;
    is_trained_model?: boolean;
    threshold?: number;
    device?: string;
  };
  assessment?: string;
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
  analyzed_at: string;
  is_demo: boolean;
  outcome: FusionOutcome;
  reason: string;
  risk_score: number; // 0..100 display score derived from total_score / module_scores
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
  metadata_module?: ModuleOutput;
  page_artifacts: PageVisualArtifact[];
  object_url?: string;
}

export interface AppSettings {
  mode: 'demo' | 'live';
  apiBaseUrl: string;
}
