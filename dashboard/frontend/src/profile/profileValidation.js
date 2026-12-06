export const TITLE_OPTIONS = [
  { value: '', label: 'None' },
  { value: 'Dr.', label: 'Dr.' },
  { value: 'Prof.', label: 'Prof.' },
  { value: 'Mr.', label: 'Mr.' },
  { value: 'Ms.', label: 'Ms.' },
];

export const PROFESSIONAL_ROLES = [
  'Doctor',
  'Radiologist',
  'Neurologist',
  'Neurosurgeon',
  'Medical Researcher',
  'Healthcare Professional',
  'Professor',
  'Student',
  'Independent Researcher',
  'Other User',
  'Other',
];

export const INSTITUTION_TYPES = [
  'Government Hospital',
  'Private Hospital',
  'Medical College',
  'Research Institute',
  'University',
  'Diagnostic Centre',
  'Independent Research',
  'Other',
];

export const CLINICAL_PRACTITIONER_ROLES = new Set([
  'Doctor',
  'Radiologist',
  'Neurologist',
  'Neurosurgeon',
  'Healthcare Professional',
]);

export function isClinicalPractitionerRole(role) {
  return CLINICAL_PRACTITIONER_ROLES.has(role);
}

export function composeLocationSummary(values) {
  const parts = [values.city, values.state, values.country]
    .map((s) => (s || '').trim())
    .filter(Boolean);
  if (parts.length > 0) return parts.join(', ');
  return (values.institution_location || '').trim();
}

export function computeProfileCompletion(values) {
  const composedLoc = composeLocationSummary(values);
  const isPractitioner = isClinicalPractitionerRole(values.role);
  const checks = [
    (values.full_name || '').trim().length >= 2,
    (values.role || '').trim().length >= 2,
    ...(isPractitioner
      ? [
          (values.designation || '').trim().length >= 2,
          (values.specialization || '').trim().length >= 2,
        ]
      : []),
    (values.institution_name || '').trim().length >= 2,
    (values.institution_type || '').trim().length >= 2,
    composedLoc.length >= 2,
  ];
  const filled = checks.filter(Boolean).length;
  return {
    filled,
    total: checks.length,
    percent: Math.round((filled / checks.length) * 100),
    isComplete: filled === checks.length,
  };
}

export function validateDoctorHospitalProfile(values) {
  const errors = {};

  if (!values.full_name || values.full_name.trim().length < 2) {
    errors.full_name = 'Full name must be at least 2 characters.';
  }
  if (!values.role || !PROFESSIONAL_ROLES.includes(values.role)) {
    errors.role = 'Please select a valid professional role.';
  }
  const isPractitioner = isClinicalPractitionerRole(values.role);
  if (isPractitioner && (!values.designation || values.designation.trim().length < 2)) {
    errors.designation = 'Professional designation is required.';
  }
  if (isPractitioner && (!values.specialization || values.specialization.trim().length < 2)) {
    errors.specialization = 'Specialization or field of study is required.';
  }
  if (values.years_of_experience !== '' && values.years_of_experience !== null && values.years_of_experience !== undefined) {
    const yrs = Number(values.years_of_experience);
    if (Number.isNaN(yrs) || !Number.isInteger(yrs) || yrs < 0 || yrs > 80) {
      errors.years_of_experience = 'Years of experience must be a whole number between 0 and 80.';
    }
  }
  if (!values.institution_name || values.institution_name.trim().length < 2) {
    errors.institution_name = 'Hospital / Institution name (or Independent Research) is required.';
  }
  if (!values.institution_type || !INSTITUTION_TYPES.includes(values.institution_type)) {
    errors.institution_type = 'Please select an institution type.';
  }
  const composedLoc = composeLocationSummary(values);
  if (composedLoc.length < 2) {
    errors.institution_location = 'Provide a City/Country or Institution Location.';
  }
  if (values.official_website && values.official_website.trim()) {
    const url = values.official_website.trim();
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      errors.official_website = 'Official website must start with http:// or https://';
    }
  }

  return errors;
}
