/**
 * Supplementary client-side failed-login protection & cooldown state.
 * Stores only non-sensitive attempt counts and expiration timestamps.
 * Never stores passwords, emails, or authentication tokens.
 */

export const STORAGE_KEY = 'nrai_signin_security_state';
export const MAX_FAILED_ATTEMPTS = 3;
export const COOLDOWN_DURATION_MS = 30 * 1000;

const DEFAULT_STATE = {
  attempts: 0,
  cooldownUntil: 0,
  serverLocked: false,
};

export function readSecurityState() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULT_STATE };
    const parsed = JSON.parse(raw);
    const attempts = Number.isFinite(parsed?.attempts) ? Math.max(0, parsed.attempts) : 0;
    const cooldownUntil = Number.isFinite(parsed?.cooldownUntil) ? Math.max(0, parsed.cooldownUntil) : 0;
    const serverLocked = Boolean(parsed?.serverLocked);

    // If cooldown has already expired, clear expired cooldown and reset attempts
    if (cooldownUntil > 0 && Date.now() >= cooldownUntil) {
      const next = { attempts: 0, cooldownUntil: 0, serverLocked };
      writeSecurityState(next);
      return next;
    }

    return { attempts, cooldownUntil, serverLocked };
  } catch {
    return { ...DEFAULT_STATE };
  }
}

export function writeSecurityState(nextState) {
  const safe = {
    attempts: Math.max(0, Number(nextState?.attempts) || 0),
    cooldownUntil: Math.max(0, Number(nextState?.cooldownUntil) || 0),
    serverLocked: Boolean(nextState?.serverLocked),
  };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(safe));
  } catch {
    // Ignore storage quota errors
  }
  return safe;
}

export function recordConfirmedIncorrectPassword() {
  const current = readSecurityState();
  // Do not restart an active cooldown
  if (current.cooldownUntil > Date.now()) {
    return current;
  }
  const nextAttempts = current.attempts + 1;
  if (nextAttempts >= MAX_FAILED_ATTEMPTS) {
    return writeSecurityState({
      attempts: MAX_FAILED_ATTEMPTS,
      cooldownUntil: Date.now() + COOLDOWN_DURATION_MS,
      serverLocked: false,
    });
  }
  return writeSecurityState({
    attempts: nextAttempts,
    cooldownUntil: 0,
    serverLocked: false,
  });
}

export function recordServerLockout() {
  const current = readSecurityState();
  return writeSecurityState({
    ...current,
    serverLocked: true,
  });
}

export function resetSecurityState() {
  return writeSecurityState({ ...DEFAULT_STATE });
}

export function formatCooldownMMSS(remainingMs) {
  const totalSeconds = Math.max(0, Math.ceil(remainingMs / 1000));
  const mins = String(Math.floor(totalSeconds / 60)).padStart(2, '0');
  const secs = String(totalSeconds % 60).padStart(2, '0');
  return `${mins}:${secs}`;
}

/**
 * Observes Clerk's sign-in attempt responses via window.fetch without inspecting
 * request bodies, passwords, or tokens. Counts ONLY confirmed Clerk
 * `form_password_incorrect` responses.
 */
export function installClerkSignInMonitor(onStateChange) {
  if (typeof window === 'undefined' || typeof window.fetch !== 'function') {
    return () => {};
  }

  const originalFetch = window.fetch;

  const wrappedFetch = async function monitoredFetch(input, init) {
    const url = typeof input === 'string' ? input : input?.url || '';
    const isClerkSignInAttempt =
      url.includes('clerk') &&
      url.includes('/v1/client/sign_ins') &&
      (url.includes('attempt_first_factor') || url.includes('attempt_second_factor'));

    const response = await originalFetch.apply(this, arguments);

    if (isClerkSignInAttempt) {
      try {
        const cloned = response.clone();
        const data = await cloned.json();
        const errors = Array.isArray(data?.errors) ? data.errors : [];
        const errorCodes = errors.map((e) => String(e?.code || '').toLowerCase());
        const errorMessages = errors.map((e) => String(e?.message || '').toLowerCase()).join(' ');

        if (
          errorCodes.includes('user_locked') ||
          errorMessages.includes('account is locked') ||
          errorMessages.includes('too many failed')
        ) {
          const next = recordServerLockout();
          onStateChange?.(next);
        } else if (errorCodes.includes('form_password_incorrect')) {
          const next = recordConfirmedIncorrectPassword();
          onStateChange?.(next);
        } else if (response.ok && data?.response?.status === 'complete') {
          const next = resetSecurityState();
          onStateChange?.(next);
        }
      } catch {
        // Ignore non-JSON or aborted responses
      }
    }

    return response;
  };

  window.fetch = wrappedFetch;

  return () => {
    if (window.fetch === wrappedFetch) {
      window.fetch = originalFetch;
    }
  };
}
