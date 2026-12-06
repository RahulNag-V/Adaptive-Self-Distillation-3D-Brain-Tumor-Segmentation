import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import {
  fetchHospitalLogoObjectUrl,
  fetchMyClinicalProfile,
  updateMyClinicalProfile,
} from './profileService';

const ProfileContext = createContext({
  profile: null,
  profileLoading: false,
  profileError: null,
  hospitalLogoObjectUrl: null,
  refreshHospitalLogo: async () => null,
  refreshProfile: async () => null,
  saveProfile: async () => null,
  isProfileModalOpen: false,
  openProfileModal: () => {},
  closeProfileModal: () => {},
  isSetupModalOpen: false,
  openSetupModal: () => {},
  closeSetupModal: () => {},
  isEditModalOpen: false,
  openEditModal: () => {},
  closeEditModal: () => {},
  isSecurityModalOpen: false,
  openSecurityModal: () => {},
  closeSecurityModal: () => {},
});

export function useClinicalProfile() {
  return useContext(ProfileContext);
}

export function ClinicalProfileProvider({ children }) {
  const { isLoaded, isSignedIn, getToken, user, justRegistered, clearJustRegistered } = useAuthentication();
  const [profile, setProfile] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState(null);
  const [hospitalLogoObjectUrl, setHospitalLogoObjectUrl] = useState(null);

  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [isSetupModalOpen, setIsSetupModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isSecurityModalOpen, setIsSecurityModalOpen] = useState(false);
  const setupCallbackRef = useRef(null);
  const logoObjectUrlRef = useRef(null);
  const promptedUserIdRef = useRef(null);

  const clearLogoUrl = useCallback(() => {
    if (logoObjectUrlRef.current) {
      window.URL.revokeObjectURL(logoObjectUrlRef.current);
      logoObjectUrlRef.current = null;
    }
    setHospitalLogoObjectUrl(null);
  }, []);

  const acquireTokenWithRetry = useCallback(async () => {
    for (let attempt = 0; attempt < 3; attempt += 1) {
      const tok = await getToken();
      if (tok) return tok;
      await new Promise((r) => setTimeout(r, 150));
    }
    return null;
  }, [getToken]);

  const refreshHospitalLogo = useCallback(async () => {
    if (!isSignedIn) {
      clearLogoUrl();
      return null;
    }
    try {
      const token = await acquireTokenWithRetry();
      if (!token) return null;
      const nextUrl = await fetchHospitalLogoObjectUrl(token);
      if (logoObjectUrlRef.current && logoObjectUrlRef.current !== nextUrl) {
        window.URL.revokeObjectURL(logoObjectUrlRef.current);
      }
      logoObjectUrlRef.current = nextUrl;
      setHospitalLogoObjectUrl(nextUrl);
      return nextUrl;
    } catch {
      return null;
    }
  }, [isSignedIn, acquireTokenWithRetry, clearLogoUrl]);

  const refreshProfile = useCallback(async () => {
    if (!isSignedIn) {
      setProfile(null);
      clearLogoUrl();
      return null;
    }
    setProfileLoading(true);
    setProfileError(null);
    try {
      const token = await acquireTokenWithRetry();
      if (!token) {
        throw new Error('Authentication session token is still initializing. Please retry.');
      }
      const data = await fetchMyClinicalProfile(token);
      setProfile(data);
      if (data?.has_hospital_logo) {
        await refreshHospitalLogo();
      } else {
        clearLogoUrl();
      }
      return data;
    } catch (err) {
      const msg = err?.message || 'Unable to load Doctor & Hospital Profile.';
      setProfileError(msg);
      return null;
    } finally {
      setProfileLoading(false);
    }
  }, [isSignedIn, acquireTokenWithRetry, clearLogoUrl, refreshHospitalLogo]);

  useEffect(() => {
    if (!isLoaded) return;
    if (!isSignedIn) {
      setProfile(null);
      setProfileError(null);
      clearLogoUrl();
      setIsProfileModalOpen(false);
      setIsSetupModalOpen(false);
      setIsEditModalOpen(false);
      setIsSecurityModalOpen(false);
      setupCallbackRef.current = null;
      return;
    }
    refreshProfile();
  }, [isLoaded, isSignedIn, user?.id, refreshProfile, clearLogoUrl]);

  const saveProfile = useCallback(
    async (payload) => {
      const token = await acquireTokenWithRetry();
      if (!token) {
        throw new Error('Authentication session expired. Please sign in again.');
      }
      const updated = await updateMyClinicalProfile(token, payload);
      setProfile(updated);
      setProfileError(null);
      return updated;
    },
    [acquireTokenWithRetry]
  );

  const openProfileModal = useCallback(() => {
    setIsProfileModalOpen(true);
    if (isSignedIn && (!profile || profileError)) {
      refreshProfile();
    }
  }, [isSignedIn, profile, profileError, refreshProfile]);

  const closeProfileModal = useCallback(() => setIsProfileModalOpen(false), []);

  const openSetupModal = useCallback((onComplete = null) => {
    setupCallbackRef.current = typeof onComplete === 'function' ? onComplete : null;
    setIsSetupModalOpen(true);
  }, []);

  const closeSetupModal = useCallback((completedProfile = null) => {
    setIsSetupModalOpen(false);
    const cb = setupCallbackRef.current;
    setupCallbackRef.current = null;
    if (completedProfile && completedProfile.is_complete && cb) {
      cb(completedProfile);
    }
  }, []);

  const openEditModal = useCallback(() => {
    setIsProfileModalOpen(false);
    setIsEditModalOpen(true);
  }, []);

  const closeEditModal = useCallback(() => {
    setIsEditModalOpen(false);
  }, []);

  const openSecurityModal = useCallback(() => {
    setIsProfileModalOpen(false);
    setIsSecurityModalOpen(true);
  }, []);

  const closeSecurityModal = useCallback(() => {
    setIsSecurityModalOpen(false);
  }, []);

  // Automatically open Doctor & Hospital Profile onboarding on first-time login or registration if incomplete
  useEffect(() => {
    if (!isSignedIn) {
      promptedUserIdRef.current = null;
      return;
    }
    if (!isLoaded || !user?.id || !profile) return;

    if (!profile.is_complete) {
      if (justRegistered || promptedUserIdRef.current !== user.id) {
        promptedUserIdRef.current = user.id;
        if (justRegistered) clearJustRegistered();
        setIsSetupModalOpen(true);
      }
    } else {
      promptedUserIdRef.current = user.id;
      if (justRegistered) clearJustRegistered();
    }
  }, [isLoaded, isSignedIn, user?.id, justRegistered, profile, clearJustRegistered]);

  return (
    <ProfileContext.Provider
      value={{
        profile,
        profileLoading,
        profileError,
        hospitalLogoObjectUrl,
        refreshHospitalLogo,
        refreshProfile,
        saveProfile,
        isProfileModalOpen,
        openProfileModal,
        closeProfileModal,
        isSetupModalOpen,
        openSetupModal,
        closeSetupModal,
        isEditModalOpen,
        openEditModal,
        closeEditModal,
        isSecurityModalOpen,
        openSecurityModal,
        closeSecurityModal,
      }}
    >
      {children}
    </ProfileContext.Provider>
  );
}
