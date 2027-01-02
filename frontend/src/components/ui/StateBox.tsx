import { AlertCircle, FileSearch } from 'lucide-react';

export function StateBox({
  title,
  description,
  variant = 'empty',
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  variant?: 'empty' | 'error';
  actionLabel?: string;
  onAction?: () => void;
}) {
  const Icon = variant === 'error' ? AlertCircle : FileSearch;
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-slate-200 bg-white px-6 py-10 text-center">
      <div
        className={`mb-3 flex h-10 w-10 items-center justify-center rounded-full ${
          variant === 'error' ? 'bg-red-50 text-red-600' : 'bg-slate-100 text-slate-500'
        }`}
      >
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-600">{description}</p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 rounded-md bg-[#1d4ed8] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#1e40af] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

export function TableSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4" aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-9 animate-pulse rounded bg-slate-100" />
      ))}
    </div>
  );
}
