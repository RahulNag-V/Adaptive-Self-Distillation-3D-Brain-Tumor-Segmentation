import React from 'react';
import { useAuthentication } from './AuthenticationContext';

export default function RequireAuthentication({ children, fallback = null }) {
  const { isLoaded, isSignedIn } = useAuthentication();
  if (!isLoaded || !isSignedIn) {
    return fallback;
  }
  return children;
}
