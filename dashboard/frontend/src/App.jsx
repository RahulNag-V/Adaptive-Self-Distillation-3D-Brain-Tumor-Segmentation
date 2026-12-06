import React, { useState, useEffect, Suspense, lazy } from 'react';
import AppLayout from './layouts/AppLayout';
import OverviewPage from './pages/OverviewPage';
import PageTransition from './components/PageTransition';
import PageSkeleton from './components/skeletons/PageSkeleton';
import { smoothScrollToTop } from './utils/motion';
import AuthenticationProvider from './authentication/AuthenticationProvider';
import { ClinicalProfileProvider } from './profile/ProfileContext';
import DoctorHospitalProfileModal from './profile/DoctorHospitalProfileModal';
import EditDoctorHospitalProfileModal from './profile/EditDoctorHospitalProfileModal';
import AccountSecurityModal from './profile/AccountSecurityModal';
import NeuroAssistantBridge from './components/chatbot/NeuroAssistantBridge';

// Route-level code splitting: heavy visualization and secondary pages are lazy-loaded
const UploadPage = lazy(() => import('./pages/UploadPage'));
const ViewerPage = lazy(() => import('./pages/ViewerPage'));
const ResultsPage = lazy(() => import('./pages/ResultsPage'));
const AboutPage = lazy(() => import('./pages/AboutPage'));
const ClassificationPage = lazy(() => import('./pages/ClassificationPage'));
const AdaptiveDashboardPage = lazy(() => import('./pages/AdaptiveDashboardPage'));
const ModelLabPage = lazy(() => import('./pages/ModelLabPage'));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'));
const ReportPage = lazy(() => import('./pages/ReportPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const FAQPage = lazy(() => import('./pages/FAQPage'));
const SecurityPrivacyPage = lazy(() => import('./pages/SecurityPrivacyPage'));

function ClinicalLoadingFallback({ activeTab }) {
  if (activeTab === 'overview' || activeTab === 'home' || !activeTab) {
    return null;
  }
  return <PageSkeleton tab={activeTab} />;
}

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('App ErrorBoundary caught error:', error, errorInfo);
    this.setState({ errorInfo });
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '2rem', color: '#ff6b6b', background: '#0a0f18', height: '100vh', overflow: 'auto', fontFamily: '"Times New Roman", Times, serif' }}>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 'bold' }}>Application Render Error:</h2>
          <pre style={{ whiteSpace: 'pre-wrap', marginTop: '1rem', background: '#141c2b', padding: '1rem', borderRadius: '8px', color: '#fca5a5' }}>
            {this.state.error?.toString()}
          </pre>
          <pre style={{ whiteSpace: 'pre-wrap', marginTop: '1rem', background: '#141c2b', padding: '1rem', borderRadius: '8px', color: '#94a3b8', fontSize: '0.85rem' }}>
            {this.state.errorInfo?.componentStack}
          </pre>
          <button 
            onClick={() => window.location.reload()}
            style={{ marginTop: '1rem', padding: '0.5rem 1rem', background: '#0ea5e9', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer' }}
          >
            Reload Application
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const VALID_TABS = new Set([
  'overview',
  'classify',
  'upload',
  'viewer',
  'adaptive',
  'models',
  'analytics',
  'reports',
  'settings',
  'results',
  'about',
  'faq',
  'security',
]);

export default function App() {
  const [activeTab, setActiveTab] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const tab = params.get('tab');
      if (tab && VALID_TABS.has(tab)) return tab;
    }
    return 'overview';
  });
  const [liveResult, setLiveResult] = useState(null);
  const [activePatientCaseId, setActivePatientCaseId] = useState(null);

  // Normalize invalid ?tab= query params on mount and sync with browser back/forward buttons
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const rawTab = params.get('tab');
    if (rawTab && !VALID_TABS.has(rawTab)) {
      const cleanUrl = new URL(window.location);
      cleanUrl.searchParams.delete('tab');
      window.history.replaceState({}, '', cleanUrl);
    }

    const handlePopState = () => {
      const nextParams = new URLSearchParams(window.location.search);
      const nextTab = nextParams.get('tab');
      setActiveTab(nextTab && VALID_TABS.has(nextTab) ? nextTab : 'overview');
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const handleTabChange = (requestedTab) => {
    const nextTab = VALID_TABS.has(requestedTab) ? requestedTab : 'overview';
    if (nextTab !== activeTab) {
      if (typeof window !== 'undefined') {
        const url = new URL(window.location);
        const currentUrlTab = url.searchParams.get('tab') || 'overview';
        if (currentUrlTab !== nextTab) {
          if (nextTab === 'overview') {
            url.searchParams.delete('tab');
          } else {
            url.searchParams.set('tab', nextTab);
          }
          window.history.pushState({}, '', url);
        }
      }
      setActiveTab(nextTab);
      smoothScrollToTop();
    }
  };

  const handleSegmentationComplete = (result) => {
    setLiveResult(result);
    handleTabChange('results');
  };

  const renderActivePage = () => {
    switch (activeTab) {
      case 'overview':
        return <OverviewPage onNavigate={handleTabChange} />;
      case 'classify':
        return <ClassificationPage onNavigate={handleTabChange} />;
      case 'upload':
        return (
          <UploadPage 
            onNavigate={handleTabChange} 
            onSegmentationComplete={handleSegmentationComplete}
            onPatientCaseChange={(caseId) => {
              setActivePatientCaseId(caseId || null);
              if (!caseId) {
                setLiveResult(null);
              }
            }}
            onOpenViewer={(sessionData) => {
              setLiveResult(sessionData);
              handleTabChange('viewer');
            }}
          />
        );
      case 'viewer':
        return <ViewerPage currentResult={liveResult} onNavigate={handleTabChange} />;
      case 'adaptive':
        return (
          <AdaptiveDashboardPage 
            currentResult={liveResult}
            onNavigate={handleTabChange}
            onOpenPatientInViewer={(patientId) => {
              setLiveResult({ session_id: patientId });
              handleTabChange('viewer');
            }}
          />
        );
      case 'models':
        return <ModelLabPage onNavigate={handleTabChange} />;
      case 'analytics':
        return <AnalyticsPage onNavigate={handleTabChange} />;
      case 'reports':
        return (
          <ReportPage 
            currentResult={liveResult} 
            onNavigate={handleTabChange} 
          />
        );
      case 'settings':
        return <SettingsPage onNavigate={handleTabChange} />;
      case 'results':
        return (
          <ResultsPage 
            currentResult={liveResult} 
            onNavigate={handleTabChange} 
            onClearLiveResult={() => {
              setLiveResult(null);
              setActivePatientCaseId(null);
            }}
          />
        );
      case 'about':
        return <AboutPage onNavigate={handleTabChange} />;
      case 'faq':
        return <FAQPage onNavigate={handleTabChange} />;
      case 'security':
        return <SecurityPrivacyPage onNavigate={handleTabChange} />;
      default:
        return <OverviewPage onNavigate={handleTabChange} />;
    }
  };

  return (
    <ErrorBoundary>
      <AuthenticationProvider>
        <ClinicalProfileProvider>
          <NeuroAssistantBridge
            activeTab={activeTab}
            activeCaseId={liveResult?.session_id || activePatientCaseId || null}
            onNavigateTab={handleTabChange}
          >
            <AppLayout 
              activeTab={activeTab} 
              onTabChange={handleTabChange}
            >
              <ErrorBoundary>
                <Suspense fallback={<ClinicalLoadingFallback activeTab={activeTab} />}>
                  <PageTransition pageKey={activeTab}>
                    {renderActivePage()}
                  </PageTransition>
                </Suspense>
              </ErrorBoundary>
            </AppLayout>
            <DoctorHospitalProfileModal />
            <EditDoctorHospitalProfileModal />
            <AccountSecurityModal />
          </NeuroAssistantBridge>
        </ClinicalProfileProvider>
      </AuthenticationProvider>
    </ErrorBoundary>
  );
}
