import { useCallback, useEffect, useState } from 'react';
import { apiClient } from './api/client';
import { Layout } from './components/Layout';
import { ToastBanner, type ToastMessage } from './components/ToastBanner';
import { AssistantPage } from './pages/AssistantPage';
import { DashboardPage } from './pages/DashboardPage';
import { DataManagementPage } from './pages/DataManagementPage';
import { DatasetExplorerPage } from './pages/DatasetExplorerPage';
import { SemanticSearchPage } from './pages/SemanticSearchPage';
import { SystemStatusPage } from './pages/SystemStatusPage';
import type { PageId } from './types/api';

export function App() {
  const [activePage, setActivePage] = useState<PageId>('dashboard');
  const [dbConnected, setDbConnected] = useState<boolean | null>(null);
  const [activeDatasetLabel, setActiveDatasetLabel] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = useCallback((type: ToastMessage['type'], text: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, type, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4500);
  }, []);

  const refreshHeaderMeta = useCallback(async () => {
    try {
      const dash = await apiClient.getDashboard();
      setDbConnected(dash.database_connected);
      setActiveDatasetLabel(dash.active_user_dataset?.original_filename ?? null);
    } catch {
      setDbConnected(false);
    }
  }, []);

  useEffect(() => {
    void refreshHeaderMeta();
  }, [refreshHeaderMeta]);

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      dbConnected={dbConnected}
      activeDatasetLabel={activeDatasetLabel}
    >
      {activePage === 'dashboard' && <DashboardPage onNavigate={setActivePage} />}
      {activePage === 'datasets' && (
        <DataManagementPage
          onDatasetChanged={() => void refreshHeaderMeta()}
          onNavigate={setActivePage}
          notify={notify}
        />
      )}
      {activePage === 'assistant' && <AssistantPage />}
      {activePage === 'semantic' && <SemanticSearchPage />}
      {activePage === 'explorer' && <DatasetExplorerPage />}
      {activePage === 'status' && <SystemStatusPage />}

      <ToastBanner
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((item) => item.id !== id))}
      />
    </Layout>
  );
}

export default App;
