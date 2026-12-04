import { useEffect } from 'react';
import { evaluatePasswordPolicy } from './passwordPolicy';

const CHECK_ICON_SVG =
  '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">' +
  '<circle cx="8" cy="8" r="7" fill="#15803d"/>' +
  '<path d="M4.75 8.25L7 10.5L11.5 5.75" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>' +
  '</svg>';

const NEUTRAL_ICON_SVG =
  '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">' +
  '<circle cx="8" cy="8" r="6.25" stroke="#94a3b8" stroke-width="1.5"/>' +
  '</svg>';

function isVisibleInput(el) {
  if (!el || !el.isConnected) return false;
  const style = window.getComputedStyle(el);
  return style.display !== 'none' && style.visibility !== 'hidden' && el.offsetParent !== null;
}

function findTargetPasswordInput(container, mode) {
  if (!container) return null;

  if (mode === 'profile') {
    const el = container.querySelector('input[name="newPassword"]');
    return isVisibleInput(el) ? el : null;
  }

  if (mode === 'signin') {
    const newPw = container.querySelector('input[name="newPassword"]');
    if (isVisibleInput(newPw)) return newPw;

    const pw = container.querySelector('input[name="password"]');
    if (!isVisibleInput(pw)) return null;

    // Only treat SignIn password input as a reset-password field when inside a reset flow
    const form = pw.closest('form');
    const hasConfirm = Boolean(form?.querySelector('input[name="confirmPassword"]'));
    const headingText = (container.querySelector('.cl-headerTitle, h1, h2')?.textContent || '').toLowerCase();
    if (hasConfirm || headingText.includes('reset') || headingText.includes('new password')) {
      return pw;
    }
    return null;
  }

  if (mode === 'signup') {
    const el =
      container.querySelector('input[name="password"]') ||
      container.querySelector('input[type="password"]:not([name="currentPassword"])');
    return isVisibleInput(el) ? el : null;
  }

  return null;
}

export function useClerkPasswordPolicy(containerRef, { active, mode }) {
  useEffect(() => {
    const container = containerRef?.current;
    if (!active || !container) return undefined;

    let currentInput = null;
    let checklistEl = null;
    let showError = false;
    let lastRenderedValue = null;
    let lastRenderedError = null;
    let isUpdatingChecklistDom = false;

    const renderChecklistContent = (passwordValue, showSubmitError) => {
      if (!checklistEl) return;
      if (passwordValue === lastRenderedValue && showSubmitError === lastRenderedError) {
        return;
      }

      lastRenderedValue = passwordValue;
      lastRenderedError = showSubmitError;

      const { results, isValid } = evaluatePasswordPolicy(passwordValue);

      const itemsHtml = results
        .map((rule) => {
          const stateClass = rule.satisfied ? 'is-satisfied' : 'is-pending';
          const icon = rule.satisfied ? CHECK_ICON_SVG : NEUTRAL_ICON_SVG;
          return `<li class="nrai-pw-rule ${stateClass}">${icon}<span>${rule.label}</span></li>`;
        })
        .join('');

      const errorHtml =
        showSubmitError && !isValid
          ? '<p class="nrai-pw-error" role="alert">Password must satisfy all requirements above before submitting.</p>'
          : '';

      isUpdatingChecklistDom = true;
      try {
        checklistEl.innerHTML = `<ul class="nrai-pw-list">${itemsHtml}</ul>${errorHtml}`;
      } finally {
        isUpdatingChecklistDom = false;
      }
    };

    const handleInput = () => {
      if (!currentInput || !checklistEl) return;
      const value = currentInput.value || '';
      const { isValid } = evaluatePasswordPolicy(value);
      if (isValid) showError = false;
      renderChecklistContent(value, showError);
    };

    const detachCurrent = () => {
      if (currentInput) {
        currentInput.removeEventListener('input', handleInput);
        currentInput.removeEventListener('change', handleInput);
      }
      if (checklistEl && checklistEl.parentNode) {
        isUpdatingChecklistDom = true;
        try {
          checklistEl.parentNode.removeChild(checklistEl);
        } finally {
          isUpdatingChecklistDom = false;
        }
      }
      currentInput = null;
      checklistEl = null;
      showError = false;
      lastRenderedValue = null;
      lastRenderedError = null;
    };

    const syncInputAttachment = () => {
      const target = findTargetPasswordInput(container, mode);

      // Already attached to this visible input; do NOT touch DOM on unrelated mutations
      if (target && target === currentInput && checklistEl && checklistEl.isConnected) {
        return;
      }

      detachCurrent();

      if (!target) return;

      currentInput = target;
      const anchor =
        currentInput.closest('.cl-formFieldInputGroup') ||
        currentInput.parentElement ||
        currentInput;

      checklistEl = document.createElement('div');
      checklistEl.className = 'nrai-pw-checklist';
      checklistEl.setAttribute('data-nrai-pw-checklist', 'true');

      isUpdatingChecklistDom = true;
      try {
        anchor.insertAdjacentElement('afterend', checklistEl);
      } finally {
        isUpdatingChecklistDom = false;
      }

      renderChecklistContent(currentInput.value || '', false);
      currentInput.addEventListener('input', handleInput);
      currentInput.addEventListener('change', handleInput);
    };

    const validateAndMaybeBlock = (e) => {
      const target = findTargetPasswordInput(container, mode);
      if (!target) return;

      const value = target.value || '';
      const { isValid } = evaluatePasswordPolicy(value);
      if (isValid) return;

      e.preventDefault();
      e.stopPropagation();
      if (typeof e.stopImmediatePropagation === 'function') {
        e.stopImmediatePropagation();
      }

      showError = true;
      renderChecklistContent(value, true);
      target.focus();
    };

    const handleSubmitCapture = (e) => {
      validateAndMaybeBlock(e);
    };

    const handleClickCapture = (e) => {
      const btn = e.target?.closest?.('button[type="submit"], button.cl-formButtonPrimary');
      if (!btn) return;
      if (btn.classList.contains('cl-socialButtonsBlockButton')) return;
      validateAndMaybeBlock(e);
    };

    syncInputAttachment();

    const observer = new MutationObserver((mutations) => {
      if (isUpdatingChecklistDom) return;
      const hasExternalMutation = mutations.some((m) => {
        if (!checklistEl) return true;
        return m.target !== checklistEl && !checklistEl.contains(m.target);
      });
      if (!hasExternalMutation) return;
      syncInputAttachment();
    });
    observer.observe(container, { childList: true, subtree: true });

    container.addEventListener('submit', handleSubmitCapture, true);
    container.addEventListener('click', handleClickCapture, true);

    return () => {
      observer.disconnect();
      container.removeEventListener('submit', handleSubmitCapture, true);
      container.removeEventListener('click', handleClickCapture, true);
      detachCurrent();
    };
  }, [containerRef, active, mode]);
}
