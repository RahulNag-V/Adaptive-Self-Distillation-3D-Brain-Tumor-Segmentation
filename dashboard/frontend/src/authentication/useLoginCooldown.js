import { useEffect, useState, useCallback } from 'react';
import {
  COOLDOWN_DURATION_MS,
  STORAGE_KEY,
  formatCooldownMMSS,
  installClerkSignInMonitor,
  readSecurityState,
  resetSecurityState,
} from './loginSecurity';

export function useLoginCooldown(modalRef, { isAuthModalOpen, authMode, isSignedIn }) {
  const [securityState, setSecurityState] = useState(() => readSecurityState());
  const [remainingMs, setRemainingMs] = useState(() => {
    const initial = readSecurityState();
    return initial.cooldownUntil > Date.now() ? initial.cooldownUntil - Date.now() : 0;
  });

  const syncFromStorage = useCallback(() => {
    const next = readSecurityState();
    setSecurityState(next);
    const rem = next.cooldownUntil > Date.now() ? next.cooldownUntil - Date.now() : 0;
    setRemainingMs(rem);
  }, []);

  // Reset failed-attempt counter after successful authentication
  useEffect(() => {
    if (isSignedIn) {
      const next = resetSecurityState();
      setSecurityState(next);
      setRemainingMs(0);
    }
  }, [isSignedIn]);

  // Monitor Clerk sign-in responses for confirmed incorrect passwords / lockouts
  useEffect(() => {
    const uninstall = installClerkSignInMonitor((next) => {
      setSecurityState(next);
      setRemainingMs(next.cooldownUntil > Date.now() ? next.cooldownUntil - Date.now() : 0);
    });
    return uninstall;
  }, []);

  // Cross-tab synchronization via storage event
  useEffect(() => {
    const handleStorage = (e) => {
      if (e.key === STORAGE_KEY || e.key === null) {
        syncFromStorage();
      }
    };
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, [syncFromStorage]);

  // Re-sync whenever modal opens or switches between Sign In / Sign Up
  useEffect(() => {
    if (isAuthModalOpen) {
      syncFromStorage();
    }
  }, [isAuthModalOpen, authMode, syncFromStorage]);

  // Single countdown interval active only during cooldown
  useEffect(() => {
    const targetUntil = securityState.cooldownUntil;
    if (!targetUntil || targetUntil <= Date.now()) {
      setRemainingMs(0);
      return undefined;
    }

    const updateRemaining = () => {
      const rem = targetUntil - Date.now();
      if (rem <= 0) {
        const cleared = resetSecurityState();
        setSecurityState(cleared);
        setRemainingMs(0);
        return false;
      }
      setRemainingMs(rem);
      return true;
    };

    updateRemaining();
    const timerId = window.setInterval(() => {
      if (!updateRemaining()) {
        window.clearInterval(timerId);
      }
    }, 250);

    return () => window.clearInterval(timerId);
  }, [securityState.cooldownUntil]);

  const isCooldownActive = remainingMs > 0;
  const formattedTime = formatCooldownMMSS(remainingMs);
  const progressRatio = isCooldownActive
    ? Math.max(0, Math.min(1, remainingMs / COOLDOWN_DURATION_MS))
    : 0;

  // Disable/restore Clerk's password submit button during cooldown in Sign In mode
  useEffect(() => {
    const container = modalRef?.current;
    if (!isAuthModalOpen || authMode !== 'signin' || !container) return undefined;

    const syncSubmitButton = () => {
      const hasPasswordField = Boolean(container.querySelector('input[name="password"]'));
      const buttons = container.querySelectorAll('button.cl-formButtonPrimary, button[type="submit"]');
      buttons.forEach((btn) => {
        if (btn.classList.contains('cl-socialButtonsBlockButton')) return;
        if (isCooldownActive && hasPasswordField) {
          if (!btn.dataset.nraiOriginalLabel) {
            btn.dataset.nraiOriginalLabel = btn.textContent || 'Continue';
          }
          btn.disabled = true;
          btn.setAttribute('aria-disabled', 'true');
          btn.textContent = `Locked (${formattedTime})`;
        } else {
          btn.disabled = false;
          btn.removeAttribute('aria-disabled');
          if (btn.dataset.nraiOriginalLabel) {
            btn.textContent = btn.dataset.nraiOriginalLabel;
            delete btn.dataset.nraiOriginalLabel;
          }
        }
      });
    };

    syncSubmitButton();

    const blockDuringCooldown = (e) => {
      if (!isCooldownActive) return;
      const hasPasswordField = Boolean(container.querySelector('input[name="password"]'));
      if (!hasPasswordField) return;
      const btn = e.target?.closest?.('button.cl-formButtonPrimary, button[type="submit"]');
      if (e.type === 'click' && (!btn || btn.classList.contains('cl-socialButtonsBlockButton'))) {
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      if (typeof e.stopImmediatePropagation === 'function') {
        e.stopImmediatePropagation();
      }
    };

    container.addEventListener('submit', blockDuringCooldown, true);
    container.addEventListener('click', blockDuringCooldown, true);

    return () => {
      container.removeEventListener('submit', blockDuringCooldown, true);
      container.removeEventListener('click', blockDuringCooldown, true);
    };
  }, [modalRef, isAuthModalOpen, authMode, isCooldownActive, formattedTime]);

  return {
    attempts: securityState.attempts,
    serverLocked: securityState.serverLocked,
    isCooldownActive,
    remainingMs,
    formattedTime,
    progressRatio,
  };
}
