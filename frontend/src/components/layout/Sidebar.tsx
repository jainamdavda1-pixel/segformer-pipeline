import {
  Briefcase,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Compass,
  FileText,
  GitCompareArrows,
  History,
  LayoutDashboard,
  Settings,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import { PageId } from '../../types/docutrust';

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Analyse Document', icon: Upload },
  { id: 'investigations', label: 'Investigations', icon: Briefcase },
  { id: 'history', label: 'Analysis History', icon: History },
  { id: 'explorer', label: 'Evidence Explorer', icon: Compass },
  { id: 'compare', label: 'Cross-Doc Compare', icon: GitCompareArrows },
  { id: 'reports', label: 'Reports', icon: FileText },
  { id: 'reviews', label: 'Review Management', icon: ClipboardCheck },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({
  activePage,
  onNavigate,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const highlightedId: PageId =
    activePage === 'progress' || activePage === 'results' ? 'history' : activePage;

  const content = (
    <div className="flex h-full flex-col bg-[#0b1526] text-slate-200">
      <div className="flex h-16 items-center justify-between border-b border-[#1a2b46] px-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-[#1d4ed8] text-white">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate font-[family-name:var(--font-display)] text-sm font-bold tracking-tight text-white">
                DocuTrust
              </div>
              <div className="truncate text-[10px] text-slate-400">Visual &amp; Evidence Forensics</div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation"
          className="rounded p-1 text-slate-400 hover:bg-[#122038] hover:text-white lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="dt-scroll flex-1 space-y-1 overflow-y-auto px-2.5 py-4" aria-label="Primary">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
          const isActive = highlightedId === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => {
                onNavigate(id);
                onCloseMobile();
              }}
              aria-current={isActive ? 'page' : undefined}
              className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
                isActive
                  ? 'bg-[#172844] text-white'
                  : 'text-slate-300 hover:bg-[#122038] hover:text-white'
              }`}
            >
              <Icon
                className={`h-4 w-4 shrink-0 ${isActive ? 'text-teal-400' : 'text-slate-400'}`}
                aria-hidden="true"
              />
              {!collapsed && <span className="truncate">{label}</span>}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-[#1a2b46] p-3">
        <button
          type="button"
          onClick={onToggleCollapse}
          className="hidden w-full items-center justify-center gap-2 rounded-md px-2 py-1.5 text-xs text-slate-400 hover:bg-[#122038] hover:text-white lg:flex"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          {!collapsed && <span>Collapse</span>}
        </button>
        <div className="mt-2 flex items-center gap-2.5 px-1.5 pt-2">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#172844] font-mono text-xs font-semibold text-teal-400">
            FA
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-white">Forensic Analyst</div>
              <div className="truncate text-[11px] text-slate-400">Compliance Review</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside
        className={`hidden shrink-0 transition-[width] duration-200 lg:block ${
          collapsed ? 'w-[72px]' : 'w-[252px]'
        }`}
      >
        <div className="fixed inset-y-0 left-0 z-30" style={{ width: collapsed ? 72 : 252 }}>
          {content}
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/55 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-[264px] max-w-[82vw]">{content}</aside>
        </div>
      )}
    </>
  );
}
