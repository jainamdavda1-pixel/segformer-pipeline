import { useState } from 'react';
import { AnalysisRecord, AppSettings, PageId } from './types/docutrust';
import { DEMO_RECORDS } from './services/demoData';
import { analyzeDocumentLive } from './services/api';
import { Sidebar } from './components/layout/Sidebar';
import { TopHeader } from './components/layout/TopHeader';
import { DashboardPage } from './pages/DashboardPage';
import { UploadPage } from './pages/UploadPage';
import { AnalysisProgressPage } from './pages/AnalysisProgressPage';
import { ResultsPage } from './pages/ResultsPage';
import { HistoryPage } from './pages/HistoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const [page, setPage] = useState<PageId>('dashboard');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [records, setRecords] = useState<AnalysisRecord[]>(DEMO_RECORDS);
  const [activeRecord, setActiveRecord] = useState<AnalysisRecord>(DEMO_RECORDS[0]);
  const [settings, setSettings] = useState<AppSettings>({
    mode: 'live',
    apiBaseUrl: 'http://127.0.0.1:8000',
  });
  const [progressFile, setProgressFile] = useState('');
  const [progressStage, setProgressStage] = useState(0);
  const [progressError, setProgressError] = useState<string | null>(null);

  const openRecord = (rec: AnalysisRecord) => {
    setActiveRecord(rec);
    setPage('results');
  };

  const handleStartLiveAnalysis = async (
    file: File,
    options: { dpi: number; threshold: number; device: string },
  ) => {
    setProgressFile(file.name);
    setProgressError(null);
    setProgressStage(0);
    setPage('progress');

    if (settings.mode === 'demo') {
      setTimeout(() => setProgressStage(3), 250);
      setTimeout(() => {
        openRecord(DEMO_RECORDS[0]);
      }, 600);
      return;
    }

    try {
      const timer = setInterval(() => {
        setProgressStage((s) => (s < 3 ? s + 1 : s));
      }, 450);
      const result = await analyzeDocumentLive(settings.apiBaseUrl, file, options);
      clearInterval(timer);
      if (file.type.startsWith('image/')) {
        result.object_url = URL.createObjectURL(file);
      }
      setProgressStage(3);
      setRecords((prev) => [result, ...prev]);
      setActiveRecord(result);
      setPage('results');
    } catch (err) {
      setProgressError(err instanceof Error ? err.message : 'Live analysis request failed.');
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
              onSelectRecord={openRecord}
              onNewAnalysis={() => setPage('upload')}
            />
          )}
          {page === 'upload' && (
            <UploadPage
              isLiveMode={settings.mode === 'live'}
              onStartLiveAnalysis={handleStartLiveAnalysis}
              onLaunchDemoCase={openRecord}
            />
          )}
          {page === 'progress' && (
            <AnalysisProgressPage
              filename={progressFile}
              activeStageIndex={progressStage}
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
            />
          )}
          {page === 'history' && <HistoryPage records={records} onSelectRecord={openRecord} />}
          {page === 'reports' && (
            <ReportsPage
              record={activeRecord}
              records={records}
              onSelectRecord={setActiveRecord}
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
