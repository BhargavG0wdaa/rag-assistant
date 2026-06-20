import { useState, useEffect, useCallback, useRef } from 'react';
import type { UserOut } from '../services/api';
import { AppProvider, useAppContext } from './AppContext';
import { AuthPage } from '../features/auth';
import { Sidebar } from '../features/sidebar';
import { ChatPanel } from '../features/chat';
import { KnowledgeBuilder } from '../features/knowledge-builder';
import { ResizeHandle } from '../shared/components/ResizeHandle';
import { getToken, clearToken, authApi } from '../services/api';
import './App.css';

// Panel ratios:
// 3 panels (project selected): 22% / 53% / 25%
// 2 panels (no project):       25% / 75%

function AppLayout() {
  const { selectedProjectId, isKBVisible } = useAppContext();
  const showKB = isKBVisible && !!selectedProjectId;

  const [sidebarPct, setSidebarPct] = useState(25);
  const [kbPct, setKbPct] = useState(25);

  // Track previous showKB to detect transitions
  const prevShowKB = useRef(showKB);
  useEffect(() => {
    if (prevShowKB.current !== showKB) {
      if (showKB) {
        setSidebarPct(22);
        setKbPct(25);
      } else {
        setSidebarPct(25);
      }
      prevShowKB.current = showKB;
    }
  }, [showKB]);

  const handleSidebarResize = useCallback((delta: number) => {
    const pctDelta = (delta / window.innerWidth) * 100;
    setSidebarPct((p) => Math.min(35, Math.max(15, p + pctDelta)));
  }, []);

  const handleKbResize = useCallback((delta: number) => {
    const pctDelta = (delta / window.innerWidth) * 100;
    setKbPct((p) => Math.min(40, Math.max(18, p - pctDelta)));
  }, []);

  const chatPct = showKB ? 100 - sidebarPct - kbPct : 100 - sidebarPct;

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <div style={{ width: `${sidebarPct}%`, flexShrink: 0, height: '100%' }}>
        <Sidebar />
      </div>

      <ResizeHandle onResize={handleSidebarResize} direction="right" />

      {/* Chat */}
      <div style={{ width: `${chatPct}%`, minWidth: 0, height: '100%' }}>
        <ChatPanel />
      </div>

      {/* Knowledge Builder — appears when a project is selected */}
      {showKB && (
        <>
          <ResizeHandle onResize={handleKbResize} direction="right" />
          <div style={{ width: `${kbPct}%`, flexShrink: 0, height: '100%' }}>
            <KnowledgeBuilder />
          </div>
        </>
      )}
    </div>
  );
}

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [checkingToken, setCheckingToken] = useState(true);
  const [user, setUser] = useState<UserOut | null>(null);

  // On mount: check if a valid token already exists in localStorage
  useEffect(() => {
    const token = getToken();
    if (!token) {
      setCheckingToken(false);
      return;
    }
    // Validate token with backend
    authApi
      .getMe()
      .then((u) => {
        setUser(u);
        setIsAuthenticated(true);
      })
      .catch(() => clearToken())
      .finally(() => setCheckingToken(false));
  }, []);

  const handleLogin = async () => {
    try {
      const u = await authApi.getMe();
      setUser(u);
    } catch { /* token was just set, user will be fetched */ }
    setIsAuthenticated(true);
  };

  const handleLogout = () => {
    clearToken();
    setUser(null);
    setIsAuthenticated(false);
  };

  // Show nothing while checking existing token (prevents flash)
  if (checkingToken) return null;

  if (!isAuthenticated) {
    return <AuthPage onLogin={handleLogin} />;
  }

  return (
    <AppProvider user={user} logout={handleLogout}>
      <AppLayout />
    </AppProvider>
  );
}

export default App;
