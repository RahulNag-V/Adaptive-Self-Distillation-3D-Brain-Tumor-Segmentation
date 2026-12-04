import { useCallback } from 'react';
import { useAuthentication } from './AuthenticationContext';

export function useReportAuthentication() {
  const { isClerkConfigured, isSignedIn, openAuthModal, getToken } = useAuthentication();

  const ensureAuthenticatedForExport = useCallback(
    (onAuthenticated) => {
      if (!isSignedIn) {
        openAuthModal(
          isClerkConfigured
            ? 'Please sign in with Google or Email OTP to complete your professional profile and export the Clinical MRI Analysis Report.'
            : 'Clerk authentication must be configured before protected Clinical Report PDF Download or Print.',
          onAuthenticated
        );
        return false;
      }
      if (typeof onAuthenticated === 'function') {
        onAuthenticated();
      }
      return true;
    },
    [isClerkConfigured, isSignedIn, openAuthModal]
  );

  return {
    isClerkConfigured,
    isSignedIn,
    getToken,
    ensureAuthenticatedForExport,
  };
}
