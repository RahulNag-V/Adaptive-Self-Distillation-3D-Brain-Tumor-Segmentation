import React, { createContext, useContext } from 'react';

export const AuthenticationContext = createContext({
  isClerkConfigured: false,
  isLoaded: true,
  isSignedIn: false,
  user: null,
  getToken: async () => null,
  signOut: async () => {},
  isAuthModalOpen: false,
  authMode: 'signin',
  setAuthMode: () => {},
  authModalReason: '',
  justRegistered: false,
  clearJustRegistered: () => {},
  openAuthModal: () => {},
  closeAuthModal: () => {},
});

export function useAuthentication() {
  return useContext(AuthenticationContext);
}
