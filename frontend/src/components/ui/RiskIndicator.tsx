import { AlertOctagon, AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { RiskLevel, SeverityLevel } from '../../types/docutrust';

export function RiskIndicator({ level, label }: { level: RiskLevel; label?: string }) {
  const cfg = {
    low: { Icon: CheckCircle2, cls: 'text-emerald-700', text: label ?? 'Low Risk' },
    medium: { Icon: AlertTriangle, cls: 'text-amber-800', text: label ?? 'Requires Review' },
    high: { Icon: ShieldAlert, cls: 'text-red-700', text: label ?? 'High Risk' },
    critical: { Icon: AlertOctagon, cls: 'text-red-800', text: label ?? 'Critical' },
    info: { Icon: Info, cls: 'text-slate-600', text: label ?? 'Informational' },
  }[level];

  const { Icon, cls, text } = cfg;
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${cls}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{text}</span>
    </span>
  );
}

export function SeverityText({ severity }: { severity?: SeverityLevel }) {
  const level: SeverityLevel = severity ?? 'medium';
  const cfg = {
    low: { Icon: CheckCircle2, cls: 'text-teal-700', text: 'Low' },
    medium: { Icon: AlertTriangle, cls: 'text-amber-700', text: 'Medium' },
    high: { Icon: ShieldAlert, cls: 'text-red-600', text: 'High' },
    critical: { Icon: AlertOctagon, cls: 'text-red-800', text: 'Critical' },
    info: { Icon: Info, cls: 'text-slate-600', text: 'Info' },
  }[level];

  const { Icon, cls, text } = cfg;
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-medium ${cls}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{text}</span>
    </span>
  );
}
