import React, { useState, useCallback, useMemo, useEffect, useRef } from 'react';
import { ClerkProvider, useAuth, useUser, useClerk } from '@clerk/react';
import { AuthenticationContext } from './AuthenticationContext';
import AuthenticationModal from './AuthenticationModal';
import { setAuthTokenProvider } from '../api/client';

const PUBLISHABLE_KEY = (import.meta.env.VITE_CLERK_PUBLISHABLE_KEY || '').trim();
const HAS_CLERK_KEY = Boolean(PUBLISHABLE_KEY && (PUBLISHABLE_KEY.startsWith('pk_test_') || PUBLISHABLE_KEY.startsWith('pk_live_')));

function ClerkAuthBridge({ children }) {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const { user } = useUser();
  const { signOut: clerkSignOut } = useClerk();

  useEffect(() => {
    setAuthTokenProvider(isSignedIn ? getToken : null);
    return () => setAuthTokenProvider(null);
  }, [isSignedIn, getToken]);

  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState('signin');
  const [authModalReason, setAuthModalReason] = useState('');
  const [justRegistered, setJustRegistered] = useState(false);
  const pendingSuccessRef = useRef(null);

  const openAuthModal = useCallback((reason = '', onSuccess = null, mode = 'signin') => {
    setAuthModalReason(reason || '');
    setAuthMode(mode === 'signup' ? 'signup' : 'signin');
    pendingSuccessRef.current = typeof onSuccess === 'function' ? onSuccess : null;
    setIsAuthModalOpen(true);
  }, []);

  const closeAuthModal = useCallback(() => {
    setIsAuthModalOpen(false);
    setAuthModalReason('');
    setAuthMode('signin');
    pendingSuccessRef.current = null;
  }, []);

  const clearJustRegistered = useCallback(() => {
    setJustRegistered(false);
  }, []);

  // Automatically close auth modal and resume pending action or trigger onboarding when signed in
  useEffect(() => {
    if (isLoaded && isSignedIn && isAuthModalOpen) {
      const cb = pendingSuccessRef.current;
      const wasSignUp = authMode === 'signup';
      pendingSuccessRef.current = null;
      setIsAuthModalOpen(false);
      setAuthModalReason('');
      setAuthMode('signin');
      if (cb) {
        cb();
      } else if (wasSignUp) {
        setJustRegistered(true);
      }
    }
  }, [isLoaded, isSignedIn, isAuthModalOpen, authMode]);

  const handleSignOut = useCallback(async () => {
    setJustRegistered(false);
    await clerkSignOut();
  }, [clerkSignOut]);

  const normalizedUser = useMemo(() => {
    if (!user) return null;
    const primaryEmail = user.primaryEmailAddress?.emailAddress || '';
    const emailVerified = user.primaryEmailAddress?.verification?.status === 'verified';
    const fullName =
      user.fullName ||
      [user.firstName, user.lastName].filter(Boolean).join(' ').trim() ||
      primaryEmail ||
      'Authenticated User';
    return {
      id: user.id,
      fullName,
      firstName: user.firstName || '',
      lastName: user.lastName || '',
      email: primaryEmail,
      emailVerified,
      imageUrl: user.imageUrl || '',
    };
  }, [user]);

  const value = useMemo(() => ({
    isClerkConfigured: true,
    isLoaded,
    isSignedIn: Boolean(isSignedIn),
    user: normalizedUser,
    getToken,
    signOut: handleSignOut,
    isAuthModalOpen,
    authMode,
    setAuthMode,
    authModalReason,
    justRegistered,
    clearJustRegistered,
    openAuthModal,
    closeAuthModal,
  }), [
    isLoaded,
    isSignedIn,
    normalizedUser,
    getToken,
    handleSignOut,
    isAuthModalOpen,
    authMode,
    authModalReason,
    justRegistered,
    clearJustRegistered,
    openAuthModal,
    closeAuthModal,
  ]);

  return (
    <AuthenticationContext.Provider value={value}>
      {children}
      <AuthenticationModal />
    </AuthenticationContext.Provider>
  );
}

function UnconfiguredAuthProvider({ children }) {
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState('signin');
  const [authModalReason, setAuthModalReason] = useState('');

  const openAuthModal = useCallback((reason = '', _onSuccess = null, mode = 'signin') => {
    setAuthModalReason(reason || '');
    setAuthMode(mode === 'signup' ? 'signup' : 'signin');
    setIsAuthModalOpen(true);
  }, []);

  const closeAuthModal = useCallback(() => {
    setIsAuthModalOpen(false);
    setAuthModalReason('');
    setAuthMode('signin');
  }, []);

  const value = useMemo(() => ({
    isClerkConfigured: false,
    isLoaded: true,
    isSignedIn: false,
    user: null,
    getToken: async () => null,
    signOut: async () => {},
    isAuthModalOpen,
    authMode,
    setAuthMode,
    authModalReason,
    justRegistered: false,
    clearJustRegistered: () => {},
    openAuthModal,
    closeAuthModal,
  }), [isAuthModalOpen, authMode, authModalReason, openAuthModal, closeAuthModal]);

  return (
    <AuthenticationContext.Provider value={value}>
      {children}
      <AuthenticationModal />
    </AuthenticationContext.Provider>
  );
}

const CLERK_LOCALIZATION = {
  signIn: {
    start: {
      title: 'Welcome to Neuro Resonence AI',
      subtitle: 'Sign in to access your professional healthcare profile and personalized clinical reports.',
    },
  },
  signUp: {
    start: {
      title: 'Create Your Professional Account',
      subtitle: 'Join Neuro Resonence AI using Google or Email OTP verification.',
    },
  },
};

export default function AuthenticationProvider({ children }) {
  if (!HAS_CLERK_KEY) {
    return <UnconfiguredAuthProvider>{children}</UnconfiguredAuthProvider>;
  }

  return (
    <ClerkProvider publishableKey={PUBLISHABLE_KEY} localization={CLERK_LOCALIZATION}>
      <ClerkAuthBridge>{children}</ClerkAuthBridge>
    </ClerkProvider>
  );
}
