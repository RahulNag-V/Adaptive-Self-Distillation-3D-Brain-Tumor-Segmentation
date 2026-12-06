import React from 'react';
import { useAuthentication } from '../../authentication/AuthenticationContext';
import { NeuroAssistantProvider } from '../../context/NeuroAssistantContext';
import { NeuroChatbot } from './NeuroChatbot';

export default function NeuroAssistantBridge({
  activeTab,
  activeCaseId,
  onNavigateTab,
  children,
}) {
  const { isLoaded, isSignedIn, user, getToken } = useAuthentication();

  const authOptions = React.useMemo(
    () => ({
      getToken:
        isLoaded && isSignedIn && typeof getToken === 'function'
          ? getToken
          : undefined,
      userId: isLoaded && isSignedIn ? user?.id || null : null,
    }),
    [isLoaded, isSignedIn, user?.id, getToken]
  );

  const handleNavigate = (event) => {
    if (typeof onNavigateTab === 'function') {
      onNavigateTab('reports');
    }
    if (event?.destination && typeof document !== 'undefined') {
      setTimeout(() => {
        const target =
          document.getElementById(event.destination) ||
          document.querySelector(`[data-report-section="${event.destination}"]`);
        if (target && typeof target.scrollIntoView === 'function') {
          target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }, 150);
    }
  };

  return (
    <NeuroAssistantProvider
      currentRoute={activeTab}
      excludedRoutes={['overview', 'viewer']}
      activeCaseId={activeCaseId || null}
      auth={authOptions}
      onNavigate={handleNavigate}
    >
      {children}
      <NeuroChatbot />
    </NeuroAssistantProvider>
  );
}
