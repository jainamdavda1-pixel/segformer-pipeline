import { useState } from 'react';
import { AnalysisRecord, AppSettings, Investigation, PageId } from './types/docutrust';
import { analyzeDocumentLive } from './services/api';
import { Sidebar } from './components/layout/Sidebar';
import { TopHeader } from './components/layout/TopHeader';
import { DashboardPage } from './pages/DashboardPage';
import { UploadPage } from './pages/UploadPage';
import { AnalysisProgressPage, BatchItemStatus } from './pages/AnalysisProgressPage';
import { ResultsPage } from './pages/ResultsPage';
import { InvestigationsPage } from './pages/InvestigationsPage';
import { EvidenceExplorerPage } from './pages/EvidenceExplorerPage';
import { ReviewManagementPage } from './pages/ReviewManagementPage';
import { ComparePage } from './pages/ComparePage';
import { HistoryPage } from './pages/HistoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const [page, setPage] = useState<PageId>('dashboard');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [records, setRecords] = useState<AnalysisRecord[]>([]);
  const [activeRecord, setActiveRecord] = useState<AnalysisRecord | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [settings, setSettings] = useState<AppSettings>({
    mode: 'live',
    apiBaseUrl: 'http://127.0.0.1:8000',
    defaultThreshold: 0.5,
    defaultDpi: 200,
    defaultDevice: 'auto',
  });
  const [progressFile, setProgressFile] = useState('');
  const [progressError, setProgressError] = useState<string | null>(null);
  const [batchItems, setBatchItems] = useState<BatchItemStatus[]>([]);

  const openRecord = (rec: AnalysisRecord) => {
    setActiveRecord(rec);
    setPage('results');
  };

  const handleStartLiveAnalysis = async (
    files: File[],
    options: { dpi: number; threshold: number; device: string },
  ) => {
    setProgressError(null);
    setBatchItems(files.map((f, i) => ({ filename: f.name, status: i === 0 ? 'running' : 'queued' })));
    setProgressFile(files[0]?.name ?? '');
    setPage('progress');

    if (settings.mode === 'demo') {
      setProgressError('No hardcoded demo documents are bundled. Switch to Live Backend Mode to analyse files.');
      return;
    }

    const completed: AnalysisRecord[] = [];
    const errors: string[] = [];

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      setProgressFile(file.name);
      setBatchItems((prev) =>
        prev.map((item, idx) => (idx === i ? { ...item, status: 'running' } : item)),
      );

      try {
        const result = await analyzeDocumentLive(settings.apiBaseUrl, file, options);
        if (file.type.startsWith('image/')) {
          result.object_url = URL.createObjectURL(file);
        }
        completed.push(result);
        setBatchItems((prev) =>
          prev.map((item, idx) => (idx === i ? { ...item, status: 'done' } : item)),
        );
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Live analysis request failed.';
        errors.push(`${file.name}: ${msg}`);
        setBatchItems((prev) =>
          prev.map((item, idx) => (idx === i ? { ...item, status: 'error', error: msg } : item)),
        );
      }
    }

    if (completed.length > 0) {
      setRecords((prev) => [...completed.reverse(), ...prev]);
      setActiveRecord(completed[completed.length - 1]);
      setPage('results');
    } else {
      setProgressError(errors.join(' | ') || 'All document analyses failed.');
    }
  };

  return (
    <div className="flex min-h-screen bg-[#f4f6f9]">
      <Sidebar
        activePage={page}
        onNavigate={setPage}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader
          activePage={page}
          activeFilename={activeRecord?.filename}
          isDemoMode={settings.mode === 'demo'}
          onOpenMobileMenu={() => setMobileOpen(true)}
          onNavigate={setPage}
        />

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {page === 'dashboard' && (
            <DashboardPage
              records={records}
              investigations={investigations}
              onSelectRecord={openRecord}
              onOpenInvestigations={() => setPage('investigations')}
              onNewAnalysis={() => setPage('upload')}
            />
          )}
          {page === 'upload' && (
            <UploadPage
              isLiveMode={settings.mode === 'live'}
              onStartLiveAnalysis={handleStartLiveAnalysis}
            />
          )}
          {page === 'investigations' && (
            <InvestigationsPage
              investigations={investigations}
              records={records}
              isLiveMode={settings.mode === 'live'}
              apiBaseUrl={settings.apiBaseUrl}
              onSetInvestigations={setInvestigations}
              onOpenDocument={openRecord}
            />
          )}
          {page === 'progress' && (
            <AnalysisProgressPage
              filename={progressFile}
              batchItems={batchItems}
              errorMessage={progressError}
              onRetry={() => setPage('upload')}
            />
          )}
          {page === 'results' && (
            <ResultsPage
              record={activeRecord}
              records={records}
              onSelectRecord={setActiveRecord}
              onOpenReport={() => setPage('reports')}
              onGoUpload={() => setPage('upload')}
            />
          )}
          {page === 'explorer' && (
            <EvidenceExplorerPage
              records={records}
              onInspectInViewer={(rec) => openRecord(rec)}
            />
          )}
          {page === 'compare' && (
            <ComparePage
              records={records}
              apiBaseUrl={settings.apiBaseUrl}
              isLiveMode={settings.mode === 'live'}
            />
          )}
          {page === 'history' && <HistoryPage records={records} onSelectRecord={openRecord} />}
          {page === 'reports' && (
            <ReportsPage
              record={activeRecord}
              records={records}
              onSelectRecord={setActiveRecord}
              onGoUpload={() => setPage('upload')}
            />
          )}
          {page === 'reviews' && (
            <ReviewManagementPage
              records={records}
              investigations={investigations}
              isLiveMode={settings.mode === 'live'}
              apiBaseUrl={settings.apiBaseUrl}
              onSelectRecord={openRecord}
            />
          )}
          {page === 'settings' && (
            <SettingsPage settings={settings} onUpdateSettings={setSettings} />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
