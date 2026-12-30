import { useCallback, useEffect, useState } from 'react';
import { apiClient, getStoredToken, setStoredToken } from './api/client';
import { AuthModal } from './components/AuthModal';
import { Layout } from './components/Layout';
import { ToastBanner, type ToastMessage } from './components/ToastBanner';
import { AssistantPage } from './pages/AssistantPage';
import { DataManagementPage } from './pages/DataManagementPage';
import { DatasetOverviewPage } from './pages/DatasetOverviewPage';
import { DemoSpacePage } from './pages/DemoSpacePage';
import { HomePage } from './pages/HomePage';
import { SystemStatusPage } from './pages/SystemStatusPage';
import type { PageId, PrivacyStatus, UserInfo } from './types/api';

export function App() {
  const [activePage, setActivePage] = useState<PageId>('home');
  const [activeDatasetLabel, setActiveDatasetLabel] = useState<string | null>(null);
  const [privacy, setPrivacy] = useState<PrivacyStatus | null>(null);
  const [user, setUser] = useState<UserInfo | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [demoMode, setDemoMode] = useState<'olist' | 'arxiv' | null>(null);
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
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
      const [listRes, privRes] = await Promise.allSettled([
        apiClient.listDatasets(),
        apiClient.getPrivacyStatus(),
      ]);
      if (listRes.status === 'fulfilled') {
        const active =
          listRes.value.active_dataset ||
          listRes.value.datasets.find((d) => d.is_active) ||
          null;
        setActiveDatasetLabel(
          active ? active.display_name || active.original_filename : null,
        );
      }
      if (privRes.status === 'fulfilled') {
        setPrivacy(privRes.value);
      }
    } catch {
      // Keep UI responsive
    }
  }, []);

  useEffect(() => {
    if (getStoredToken()) {
      apiClient
        .getMe()
        .then(setUser)
        .catch(() => {
          setStoredToken(null);
          setUser(null);
        });
    }
    void refreshHeaderMeta();
  }, [refreshHeaderMeta]);

  const handleAuthenticated = (authedUser: UserInfo) => {
    setUser(authedUser);
    notify('success', `Bienvenue ${authedUser.display_name} !`);
    void refreshHeaderMeta();
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setActiveDatasetLabel(null);
    if (activePage === 'admin') {
      setActivePage('home');
    }
    notify('info', 'Vous êtes déconnecté.');
    void refreshHeaderMeta();
  };

  const handleAskSuggested = (q: string) => {
    setDemoMode(null);
    setPendingQuestion(q);
    setActivePage('assistant');
  };

  const handleLaunchDemoAssistant = (mode: 'olist' | 'arxiv', initialQ?: string) => {
    setDemoMode(mode);
    setPendingQuestion(initialQ || null);
    setActivePage('assistant');
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      activeDatasetLabel={activeDatasetLabel}
      privacy={privacy}
      user={user}
      onOpenAuth={() => setAuthModalOpen(true)}
      onLogout={handleLogout}
    >
      {activePage === 'home' && (
        <HomePage
          onNavigate={setActivePage}
          onDatasetChanged={() => void refreshHeaderMeta()}
          notify={notify}
        />
      )}
      {activePage === 'overview' && (
        <DatasetOverviewPage
          onNavigate={setActivePage}
          onAskSuggested={handleAskSuggested}
          notify={notify}
        />
      )}
      {activePage === 'assistant' && (
        <AssistantPage
          demoMode={demoMode}
          onClearDemoMode={() => setDemoMode(null)}
          pendingQuestion={pendingQuestion}
          onConsumePendingQuestion={() => setPendingQuestion(null)}
          onNavigate={setActivePage}
          notify={notify}
        />
      )}
      {activePage === 'datasets' && (
        <DataManagementPage
          onDatasetChanged={() => void refreshHeaderMeta()}
          onNavigate={setActivePage}
          notify={notify}
        />
      )}
      {activePage === 'demos' && (
        <DemoSpacePage onLaunchDemoAssistant={handleLaunchDemoAssistant} />
      )}
      {activePage === 'admin' && user?.role === 'admin' && <SystemStatusPage />}

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={handleAuthenticated}
      />

      <ToastBanner
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((item) => item.id !== id))}
      />
    </Layout>
  );
}

export default App;
