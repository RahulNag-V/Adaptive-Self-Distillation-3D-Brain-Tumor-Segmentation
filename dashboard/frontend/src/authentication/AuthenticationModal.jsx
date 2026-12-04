import React, { useEffect, useRef, useState } from 'react';
import { SignIn } from '@clerk/react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ShieldAlert } from 'lucide-react';
import { useAuthentication } from './AuthenticationContext';
import { useClerkPasswordPolicy } from './useClerkPasswordPolicy';
import { useLoginCooldown } from './useLoginCooldown';
import LoginSecurityBanner from './LoginSecurityBanner';
import { NexusNeuroAuthShell } from '../components/ui/nexus-3d-animated-login-futuristic-authentication-ui';
import SignUpModal from './SignUpModal';
import './authentication.css';

const PAGE_TURN_HALF_MS = 400; // 400ms fold + 400ms unfold = 800ms total

export default function AuthenticationModal() {
  const {
    isClerkConfigured,
    isSignedIn,
    isAuthModalOpen,
    authMode,
    setAuthMode,
    authModalReason,
    closeAuthModal,
  } = useAuthentication();

  const prefersReducedMotion = Boolean(useReducedMotion());
  const [turnDirection, setTurnDirection] = useState(1); // 1 = SignIn -> SignUp, -1 = SignUp -> SignIn
  const [isTurning, setIsTurning] = useState(false);

  const modalRef = useRef(null);
  const closeBtnRef = useRef(null);
  const previousFocusRef = useRef(null);
  const turnTimerRef = useRef(null);

  useClerkPasswordPolicy(modalRef, {
    active: isAuthModalOpen && isClerkConfigured,
    mode: authMode,
  });

  const loginCooldown = useLoginCooldown(modalRef, {
    isAuthModalOpen: isAuthModalOpen && isClerkConfigured,
    authMode,
    isSignedIn,
  });

  useEffect(() => {
    if (!isAuthModalOpen) {
      setIsTurning(false);
      if (turnTimerRef.current) clearTimeout(turnTimerRef.current);
      return;
    }
    previousFocusRef.current = document.activeElement;
    const timer = setTimeout(() => {
      closeBtnRef.current?.focus();
    }, 30);

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeAuthModal();
      } else if (e.key === 'Tab' && modalRef.current) {
        const focusables = modalRef.current.querySelectorAll(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      clearTimeout(timer);
      if (turnTimerRef.current) clearTimeout(turnTimerRef.current);
      window.removeEventListener('keydown', handleKeyDown);
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === 'function') {
        previousFocusRef.current.focus();
      }
    };
  }, [isAuthModalOpen, closeAuthModal]);

  if (!isAuthModalOpen) return null;

  const triggerModeSwitch = (nextMode) => {
    if (isTurning || nextMode === authMode) return;
    setTurnDirection(nextMode === 'signup' ? 1 : -1);
    setIsTurning(true);
    setAuthMode(nextMode);
    if (turnTimerRef.current) clearTimeout(turnTimerRef.current);
    turnTimerRef.current = setTimeout(() => {
      setIsTurning(false);
    }, prefersReducedMotion ? 160 : PAGE_TURN_HALF_MS * 2 + 40);
  };

  // Intercept Clerk footer "Sign up" / "Sign in" link so it performs our 3D page turn inside the modal
  const handleCaptureSwitch = (e) => {
    const target = e.target;
    if (!target || typeof target.closest !== 'function') return;
    const link = target.closest('a.cl-footerActionLink, button.cl-footerActionLink');
    if (!link) return;

    const text = (link.textContent || '').trim().toLowerCase();
    if (authMode === 'signin' && text.includes('sign up')) {
      e.preventDefault();
      e.stopPropagation();
      if (e.nativeEvent && typeof e.nativeEvent.stopImmediatePropagation === 'function') {
        e.nativeEvent.stopImmediatePropagation();
      }
      triggerModeSwitch('signup');
    } else if (authMode === 'signup' && text.includes('sign in')) {
      e.preventDefault();
      e.stopPropagation();
      if (e.nativeEvent && typeof e.nativeEvent.stopImmediatePropagation === 'function') {
        e.nativeEvent.stopImmediatePropagation();
      }
      triggerModeSwitch('signin');
    }
  };

  const pageVariants = prefersReducedMotion
    ? {
        enter: { opacity: 0 },
        center: { opacity: 1, transition: { duration: 0.15 } },
        exit: { opacity: 0, transition: { duration: 0.15 } },
      }
    : {
        enter: (dir) => ({
          rotateY: dir > 0 ? 78 : -78,
          scale: 0.985,
          opacity: 0.35,
          transformOrigin: '50% 50%',
        }),
        center: {
          rotateY: 0,
          scale: 1,
          opacity: 1,
          transformOrigin: '50% 50%',
          transition: {
            duration: PAGE_TURN_HALF_MS / 1000,
            ease: [0.22, 1, 0.36, 1],
          },
        },
        exit: (dir) => ({
          rotateY: dir > 0 ? -78 : 78,
          scale: 0.985,
          opacity: 0.25,
          transformOrigin: '50% 50%',
          transition: {
            duration: PAGE_TURN_HALF_MS / 1000,
            ease: [0.55, 0.06, 0.68, 0.19],
          },
        }),
      };

  return (
    <div
      className="nrai-auth-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeAuthModal();
      }}
      role="presentation"
    >
      <div
        ref={modalRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="nrai-auth-modal-title"
        className="nrai-auth-modal"
        onClickCapture={handleCaptureSwitch}
      >
        <AnimatePresence mode="wait" custom={turnDirection} initial={false}>
          <motion.div
            key={authMode}
            custom={turnDirection}
            variants={pageVariants}
            initial="enter"
            animate="center"
            exit="exit"
            className="nrai-book-stage"
          >
            {/* Dynamic Spine Shadow Overlay during 3D page turn */}
            {!prefersReducedMotion && isTurning && (
              <motion.div
                className="nrai-page-crease"
                initial={{ opacity: 0.1 }}
                animate={{ opacity: 0.75 }}
                exit={{ opacity: 0 }}
                transition={{ duration: PAGE_TURN_HALF_MS / 1000 }}
                aria-hidden="true"
              />
            )}

            <NexusNeuroAuthShell
              mode={authMode}
              onClose={closeAuthModal}
              closeBtnRef={closeBtnRef}
              authReason={authModalReason}
            >
              {isClerkConfigured ? (
                authMode === 'signup' ? (
                  <SignUpModal />
                ) : (
                  <div className="w-full">
                    <LoginSecurityBanner {...loginCooldown} />
                    <SignIn
                      routing="virtual"
                      appearance={{
                        variables: {
                          colorPrimary: '#103B5C',
                          colorBackground: '#FFFFFF',
                          colorText: '#111827',
                          colorInputBackground: '#FFFFFF',
                          colorInputText: '#111827',
                          fontFamily: '"Times New Roman", Times, serif',
                          borderRadius: '10px',
                        },
                        elements: {
                          rootBox: 'w-full',
                          cardBox: 'w-full shadow-none border-0 rounded-none',
                          card: 'shadow-none border-0 rounded-none w-full',
                        },
                      }}
                    />
                  </div>
                )
              ) : (
                <div className="p-6 space-y-2.5 text-sm">
                  <div className="flex items-center gap-2 text-[#103B5C] font-bold">
                    <ShieldAlert className="w-5 h-5 text-amber-600 shrink-0" />
                    <span>Clerk Authentication Configuration Required</span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">
                    All public AI segmentation, 3D Workspace, and classification tools remain available without signing in.
                    Protected Clinical Report PDF Download and Print require configuring your Clerk Publishable Key in{' '}
                    <code className="px-1 py-0.5 bg-slate-100 rounded border border-slate-300">dashboard/frontend/.env</code>{' '}
                    (<code className="px-1 py-0.5 bg-slate-100 rounded border border-slate-300">VITE_CLERK_PUBLISHABLE_KEY</code>)
                    and Clerk backend credentials in{' '}
                    <code className="px-1 py-0.5 bg-slate-100 rounded border border-slate-300">dashboard/backend/.env</code>.
                  </p>
                </div>
              )}
            </NexusNeuroAuthShell>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
