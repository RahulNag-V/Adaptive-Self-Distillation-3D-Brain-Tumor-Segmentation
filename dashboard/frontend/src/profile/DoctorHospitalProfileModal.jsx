import React, { useEffect, useRef } from 'react';
import { X, Edit3, Shield, LogOut, AlertCircle, RefreshCw } from 'lucide-react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import { useClinicalProfile } from './ProfileContext';
import ProfessionalIdentityCard from './ProfessionalIdentityCard';
import ProfileCompletionIndicator from './ProfileCompletionIndicator';
import ProfessionalDetailsSection from './ProfessionalDetailsSection';
import HospitalDetailsSection from './HospitalDetailsSection';
import './profile.css';

export default function DoctorHospitalProfileModal() {
  const { user, signOut } = useAuthentication();
  const {
    profile,
    profileLoading,
    profileError,
    hospitalLogoObjectUrl,
    refreshProfile,
    isProfileModalOpen,
    closeProfileModal,
    openEditModal,
    openSecurityModal,
  } = useClinicalProfile();

  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isProfileModalOpen) return;
    setTimeout(() => closeBtnRef.current?.focus(), 30);
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeProfileModal();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isProfileModalOpen, closeProfileModal]);

  if (!isProfileModalOpen) return null;

  return (
    <div
      className="nrai-profile-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeProfileModal();
      }}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="nrai-doctor-hospital-profile-title"
        className="nrai-profile-modal"
      >
        {/* Profile Header */}
        <div className="nrai-profile-header">
          <div className="flex items-center gap-2.5 min-w-0">
            <img src="/nrai-logo.png" alt="Neuro Resonence AI" className="w-8 h-8 object-contain shrink-0" />
            <div className="min-w-0">
              <h2 id="nrai-doctor-hospital-profile-title" className="text-base font-bold text-[#103B5C] leading-tight">
                Doctor &amp; Hospital Profile
              </h2>
              <p className="text-xs text-slate-700 truncate">Professional Healthcare Workspace</p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={closeProfileModal}
            className="nrai-auth-close"
            aria-label="Close Doctor & Hospital Profile modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="nrai-profile-body space-y-4">
          {profileError && (
            <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-700 text-xs text-amber-900 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{profileError}</span>
              </div>
              <button
                type="button"
                onClick={() => refreshProfile()}
                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-white border border-amber-800 text-[11px] font-bold cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Retry</span>
              </button>
            </div>
          )}

          {/* Professional Identity & Completion */}
          <ProfessionalIdentityCard user={user} profile={profile} />
          <ProfileCompletionIndicator
            percent={profile?.completion_percent ?? 0}
            loading={profileLoading}
            label="Profile Completion (Clinical Report Export Readiness)"
          />

          {/* 2-Column Desktop / 1-Column Mobile Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ProfessionalDetailsSection profile={profile} user={user} />
            <HospitalDetailsSection profile={profile} hospitalLogoObjectUrl={hospitalLogoObjectUrl} />
          </div>

          {/* Account Management Section */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[#111111]/20">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={openEditModal}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#103B5C] text-white border border-[#111111] text-xs font-bold hover:bg-[#0c2c45] cursor-pointer"
              >
                <Edit3 className="w-3.5 h-3.5" />
                <span>{profile?.is_complete ? 'Edit Profile' : 'Complete Profile'}</span>
              </button>

              <button
                type="button"
                onClick={openSecurityModal}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white text-[#103B5C] border border-[#111111] text-xs font-bold hover:bg-[#E2F7F2] cursor-pointer"
              >
                <Shield className="w-3.5 h-3.5" />
                <span>Account Security</span>
              </button>
            </div>

            <button
              type="button"
              onClick={async () => {
                closeProfileModal();
                await signOut();
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white text-red-700 border border-[#111111] text-xs font-bold hover:bg-red-50 cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
