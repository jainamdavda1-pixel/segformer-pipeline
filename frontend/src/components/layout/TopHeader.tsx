import { Menu, Plus } from 'lucide-react';
import { PageId } from '../../types/docutrust';

const PAGE_TITLES: Record<PageId, string> = {
  dashboard: 'Dashboard',
  upload: 'Analyse Document',
  investigations: 'Investigations',
  progress: 'Analysis Progress',
  results: 'Forensic Results',
  explorer: 'Evidence Explorer',
  compare: 'Cross-Document Verification',
  history: 'Analysis History',
  reports: 'Reports',
  reviews: 'Review Management',
  settings: 'Settings',
};

export function TopHeader({
  activePage,
  activeFilename,
  isDemoMode,
  onOpenMobileMenu,
  onNavigate,
}: {
  activePage: PageId;
  activeFilename?: string;
  isDemoMode: boolean;
  onOpenMobileMenu: () => void;
  onNavigate: (page: PageId) => void;
}) {
  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
          <span className="font-semibold text-slate-900">DocuTrust</span>
          <span className="text-slate-400">/</span>
          <span className="truncate font-medium text-slate-700">{PAGE_TITLES[activePage]}</span>
          {activeFilename && (activePage === 'results' || activePage === 'progress' || activePage === 'reports') && (
            <>
              <span className="hidden text-slate-400 sm:inline">/</span>
              <span className="hidden truncate font-mono text-xs text-slate-500 sm:inline">
                {activeFilename}
              </span>
            </>
          )}
        </nav>
      </div>

      <div className="flex items-center gap-3">
        {isDemoMode ? (
          <button
            type="button"
            onClick={() => onNavigate('settings')}
            className="rounded-md border border-amber-200/80 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100/70"
          >
            Demo Data Active
          </button>
        ) : (
          <button
            type="button"
            onClick={() => onNavigate('settings')}
            className="rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700"
          >
            Live Backend Active
          </button>
        )}

        {activePage !== 'upload' && (
          <button
            type="button"
            onClick={() => onNavigate('upload')}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#1d4ed8] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1e40af] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Analyse Document</span>
          </button>
        )}
      </div>
    </header>
  );
}
