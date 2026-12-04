/**
 * Shared password policy & real-time validation helpers.
 * Applied consistently across registration, setting a password,
 * changing a password, and resetting a forgotten password.
 */

export const PASSWORD_RULES = [
  {
    id: 'minLength',
    label: 'Minimum 8 characters',
    test: (pw) => typeof pw === 'string' && pw.length >= 8,
  },
  {
    id: 'uppercase',
    label: 'At least one uppercase letter (A–Z)',
    test: (pw) => typeof pw === 'string' && /[A-Z]/.test(pw),
  },
  {
    id: 'specialChar',
    label: 'At least one special character (e.g., @, #, $, %, &, !)',
    test: (pw) =>
      typeof pw === 'string' &&
      /[!"#$%&'()*+,\-./:;<=>?@[\\\]^_`{|}~]/.test(pw),
  },
  {
    id: 'number',
    label: 'At least one numerical digit (0–9)',
    test: (pw) => typeof pw === 'string' && /[0-9]/.test(pw),
  },
];

export function evaluatePasswordPolicy(password = '') {
  const value = typeof password === 'string' ? password : '';
  const results = PASSWORD_RULES.map((rule) => ({
    id: rule.id,
    label: rule.label,
    satisfied: rule.test(value),
  }));
  const isValid = results.every((r) => r.satisfied);
  return {
    results,
    isValid,
    unmetCount: results.filter((r) => !r.satisfied).length,
  };
}
