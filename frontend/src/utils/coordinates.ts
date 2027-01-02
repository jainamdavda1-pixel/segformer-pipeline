import { RiskLevel, SeverityLevel } from '../types/docutrust';

/**
 * Convert [x1, y1, x2, y2] bounding boxes (original page pixels or 300 DPI reference)
 * into CSS percentage coordinates for responsive overlay rendering.
 */
export function scaleBboxToPercent(
  bbox: [number, number, number, number],
  pageWidthPx: number,
  pageHeightPx: number,
): { left: number; top: number; width: number; height: number } {
  const w = Math.max(1, pageWidthPx);
  const h = Math.max(1, pageHeightPx);
  const [x1, y1, x2, y2] = bbox;
  const left = Math.max(0, Math.min(100, (x1 / w) * 100));
  const top = Math.max(0, Math.min(100, (y1 / h) * 100));
  const right = Math.max(left, Math.min(100, (x2 / w) * 100));
  const bottom = Math.max(top, Math.min(100, (y2 / h) * 100));
  return {
    left,
    top,
    width: Math.max(0.5, right - left),
    height: Math.max(0.5, bottom - top),
  };
}

export function outcomeToRiskLevel(outcome: string, totalScore: number): RiskLevel {
  if (outcome === 'likely_manipulated') return totalScore >= 1.2 ? 'critical' : 'high';
  if (outcome === 'inconclusive') return totalScore >= 0.3 ? 'medium' : 'info';
  return 'low';
}

export function severityLabel(severity?: SeverityLevel): string {
  if (!severity) return 'Medium';
  return severity.charAt(0).toUpperCase() + severity.slice(1);
}
