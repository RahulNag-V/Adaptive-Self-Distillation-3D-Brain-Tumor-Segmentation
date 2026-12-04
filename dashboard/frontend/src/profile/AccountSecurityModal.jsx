import React, { useEffect, useRef } from 'react';
import { UserProfile } from '@clerk/react';
import { X, Shield } from 'lucide-react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import { useClerkPasswordPolicy } from '../authentication/useClerkPasswordPolicy';
import { useClinicalProfile } from './ProfileContext';
import './profile.css';

export default function AccountSecurityModal() {
  const { isClerkConfigured } = useAuthentication();
  const { isSecurityModalOpen, closeSecurityModal, openEditModal } = useClinicalProfile();
  const closeBtnRef = useRef(null);
  const securityBodyRef = useRef(null);

  useClerkPasswordPolicy(securityBodyRef, {
    active: isSecurityModalOpen && isClerkConfigured,
    mode: 'profile',
  });

  useEffect(() => {
    if (!isSecurityModalOpen) return;
    setTimeout(() => closeBtnRef.current?.focus(), 30);
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeSecurityModal();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isSecurityModalOpen, closeSecurityModal]);

  if (!isSecurityModalOpen) return null;

  const handleCaptureClick = (e) => {
    const target = e.target;
    if (!target || typeof target.closest !== 'function') return;
    const btn = target.closest('button');
    if (!btn) return;

    const isClerkUpdateProfileBtn =
      btn.classList.contains('cl-profileSectionPrimaryButton__profile') ||
      (btn.classList.contains('cl-profileSectionPrimaryButton') &&
        btn.textContent?.trim().toLowerCase() === 'update profile');

    if (isClerkUpdateProfileBtn) {
      e.preventDefault();
      e.stopPropagation();
      if (e.nativeEvent && typeof e.nativeEvent.stopImmediatePropagation === 'function') {
        e.nativeEvent.stopImmediatePropagation();
      }
      closeSecurityModal();
      openEditModal();
    }
  };

  return (
    <div
      className="nrai-profile-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeSecurityModal();
      }}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="nrai-security-modal-title"
        className="nrai-security-modal"
      >
        <div className="nrai-profile-header shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <Shield className="w-5 h-5 text-[#103B5C] shrink-0" />
            <div className="min-w-0">
              <h2 id="nrai-security-modal-title" className="text-base font-bold text-[#103B5C] leading-tight">
                Account Security &amp; Photo Management
              </h2>
              <p className="text-xs text-slate-700 truncate">
                Manage connected Google login, verified email, profile photograph, and active sessions
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={closeSecurityModal}
            className="nrai-auth-close shrink-0"
            aria-label="Close account security modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div ref={securityBodyRef} className="nrai-security-body" onClickCapture={handleCaptureClick}>
          {isClerkConfigured ? (
            <UserProfile
              routing="virtual"
              appearance={{
                variables: {
                  colorPrimary: '#103B5C',
                  colorBackground: '#FFFFFF',
                  colorText: '#111827',
                  fontFamily: '"Times New Roman", Times, serif',
                  borderRadius: '0.625rem',
                },
                elements: {
                  rootBox: 'w-full',
                  cardBox: 'w-full shadow-none border border-[#111111] rounded-[10px] overflow-hidden',
                  card: 'shadow-none border-0 w-full',
                },
              }}
            />
          ) : (
            <p className="text-sm text-slate-700">
              Clerk authentication is not configured yet.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
