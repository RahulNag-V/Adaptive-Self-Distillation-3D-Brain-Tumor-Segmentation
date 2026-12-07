import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  UserCheck,
  Edit3,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Loader2,
  X,
  ArrowRight,
  RotateCcw,
  Calendar,
} from 'lucide-react';
import { savePatientCaseInfo, updatePatientCaseInfo } from '../api/segmentation';

const GENDER_OPTIONS = ['Female', 'Male', 'Other', 'Not disclosed'];

function getTodayLocal() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function parseStrictIsoDate(raw) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec((raw || '').trim());
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  const day = Number(m[3]);
  const d = new Date(year, month - 1, day);
  if (d.getFullYear() !== year || d.getMonth() !== month - 1 || d.getDate() !== day) {
    return null;
  }
  return d;
}

function parseStrictDdMmYyyy(raw) {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((raw || '').trim());
  if (!m) return null;
  const day = Number(m[1]);
  const month = Number(m[2]);
  const year = Number(m[3]);
  const d = new Date(year, month - 1, day);
  if (d.getFullYear() !== year || d.getMonth() !== month - 1 || d.getDate() !== day) {
    return null;
  }
  return d;
}

function formatDdMmYyyy(d) {
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const yyyy = String(d.getFullYear());
  return `${dd}/${mm}/${yyyy}`;
}

function formatIsoDate(d) {
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const yyyy = String(d.getFullYear());
  return `${yyyy}-${mm}-${dd}`;
}

function calculateCompletedAge(dobDate, referenceDate) {
  let age = referenceDate.getFullYear() - dobDate.getFullYear();
  const mDiff = referenceDate.getMonth() - dobDate.getMonth();
  if (mDiff < 0 || (mDiff === 0 && referenceDate.getDate() < dobDate.getDate())) {
    age -= 1;
  }
  return age;
}

const INITIAL_FORM = {
  patient_name: '',
  patient_ref_id: '',
  patient_dob: '',
  patient_gender: '',
  exam_date: '',
  referring_physician: '',
  clinical_indication: '',
  clinical_notes: '',
  consent_acknowledged: false,
};

export default function PatientInformationCard({
  isSignedIn,
  patientCase,
  onPatientCaseSaved,
  onClearPatientCase,
  disabled = false,
}) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [isEditing, setIsEditing] = useState(!patientCase);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState('');
  const dobPickerRef = useRef(null);

  const todayLocal = useMemo(() => getTodayLocal(), []);
  const maxDobIso = useMemo(() => formatIsoDate(todayLocal), [todayLocal]);

  const { computedAgeDisplay, dobErrorLive, dobIsoValue } = useMemo(() => {
    const rawDob = (form.patient_dob || '').trim();
    if (!rawDob) {
      return { computedAgeDisplay: '', dobErrorLive: '', dobIsoValue: '' };
    }
    const dobDate = parseStrictDdMmYyyy(rawDob) || parseStrictIsoDate(rawDob);
    if (!dobDate) {
      return { computedAgeDisplay: '', dobErrorLive: '', dobIsoValue: '' };
    }
    const isoVal = formatIsoDate(dobDate);
    if (dobDate > todayLocal) {
      return {
        computedAgeDisplay: '',
        dobErrorLive: 'Date of Birth cannot be in the future.',
        dobIsoValue: isoVal,
      };
    }
    let refDate = todayLocal;
    const rawExam = (form.exam_date || '').trim();
    if (rawExam) {
      const parsedExam = parseStrictIsoDate(rawExam) || parseStrictDdMmYyyy(rawExam);
      if (parsedExam) {
        if (dobDate > parsedExam) {
          return {
            computedAgeDisplay: '',
            dobErrorLive: 'Date of Birth cannot be after the Examination Date.',
            dobIsoValue: isoVal,
          };
        }
        refDate = parsedExam;
      }
    }
    const age = calculateCompletedAge(dobDate, refDate);
    if (age < 0 || age > 130) {
      return {
        computedAgeDisplay: '',
        dobErrorLive: 'Calculated age must be between 0 and 130 years.',
        dobIsoValue: isoVal,
      };
    }
    return { computedAgeDisplay: String(age), dobErrorLive: '', dobIsoValue: isoVal };
  }, [form.patient_dob, form.exam_date, todayLocal]);

  useEffect(() => {
    if (!patientCase) {
      setForm(INITIAL_FORM);
      setIsEditing(true);
      setErrors({});
      setServerError('');
    } else {
      setForm({
        patient_name: patientCase.patient_name || '',
        patient_ref_id: patientCase.patient_ref_id || '',
        patient_dob: patientCase.patient_dob || '',
        patient_gender: patientCase.patient_gender || '',
        exam_date: patientCase.exam_date || '',
        referring_physician: patientCase.referring_physician || '',
        clinical_indication: patientCase.clinical_indication || '',
        clinical_notes: patientCase.clinical_notes || '',
        consent_acknowledged: Boolean(patientCase.consent_acknowledged ?? true),
      });
      setIsEditing(false);
      setErrors({});
      setServerError('');
    }
  }, [patientCase]);

  const handleChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: undefined }));
    }
    if (serverError) setServerError('');
  };

  const handleCancel = () => {
    setErrors({});
    setServerError('');
    if (patientCase) {
      setForm({
        patient_name: patientCase.patient_name || '',
        patient_ref_id: patientCase.patient_ref_id || '',
        patient_dob: patientCase.patient_dob || '',
        patient_gender: patientCase.patient_gender || '',
        exam_date: patientCase.exam_date || '',
        referring_physician: patientCase.referring_physician || '',
        clinical_indication: patientCase.clinical_indication || '',
        clinical_notes: patientCase.clinical_notes || '',
        consent_acknowledged: Boolean(patientCase.consent_acknowledged ?? true),
      });
      setIsEditing(false);
    } else {
      setForm(INITIAL_FORM);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    const cleanName = form.patient_name.trim();
    if (!cleanName) {
      nextErrors.patient_name = 'Patient full name is required.';
    }

    const rawDob = (form.patient_dob || '').trim();
    const parsedDob = parseStrictDdMmYyyy(rawDob) || parseStrictIsoDate(rawDob);
    if (!rawDob) {
      nextErrors.patient_dob = 'Date of Birth (DD/MM/YYYY) is required.';
    } else if (!parsedDob) {
      nextErrors.patient_dob = 'Enter a valid Date of Birth in DD/MM/YYYY format.';
    } else if (dobErrorLive) {
      nextErrors.patient_dob = dobErrorLive;
    } else if (computedAgeDisplay === '') {
      nextErrors.patient_dob = 'Unable to calculate age from the selected Date of Birth.';
    }

    if (!GENDER_OPTIONS.includes(form.patient_gender)) {
      nextErrors.patient_gender = 'Please select a gender option.';
    }
    if (!form.consent_acknowledged) {
      nextErrors.consent_acknowledged = 'Clinical authorization acknowledgement is required before proceeding.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setSaving(true);
    setServerError('');
    try {
      const payload = {
        case_id: patientCase?.case_id || undefined,
        patient_name: cleanName,
        patient_ref_id: form.patient_ref_id.trim(),
        patient_dob: formatDdMmYyyy(parsedDob),
        patient_gender: form.patient_gender,
        exam_date: form.exam_date.trim(),
        referring_physician: form.referring_physician.trim(),
        clinical_indication: form.clinical_indication.trim(),
        clinical_notes: form.clinical_notes.trim(),
        consent_acknowledged: true,
      };

      const res = patientCase?.case_id
        ? await updatePatientCaseInfo(patientCase.case_id, payload)
        : await savePatientCaseInfo(payload);

      if (res?.patient_case && onPatientCaseSaved) {
        onPatientCaseSaved(res.patient_case);
      }
      setIsEditing(false);
    } catch (err) {
      setServerError(err?.message || 'Unable to save patient information. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card-transparent rounded-xl p-5 space-y-4 border border-[#98D9CE]/80">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <span className="text-xs font-mono uppercase tracking-wider text-[#103B5C] font-bold flex items-center gap-1.5">
            <UserCheck className="w-3.5 h-3.5 text-[#399DBA]" />
            <span>Step 0. Patient Information (Required Before Scan Upload)</span>
          </span>
          <p className="text-xs text-[#25313D] mt-0.5">
            Enter case-specific patient details once. These details are securely bound to this scan session and automatically populated in clinical reports.
          </p>
        </div>

        {patientCase && !isEditing && (
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={disabled}
              onClick={() => setIsEditing(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-white/80 hover:bg-white text-[#103B5C] border border-[#103B5C]/30 transition-colors cursor-pointer disabled:opacity-50"
            >
              <Edit3 className="w-3.5 h-3.5" />
              <span>Edit Patient Information</span>
            </button>
            {onClearPatientCase && (
              <button
                type="button"
                disabled={disabled}
                onClick={onClearPatientCase}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-white/60 hover:bg-red-50 text-slate-700 hover:text-red-700 border border-slate-300 transition-colors cursor-pointer disabled:opacity-50"
                title="Clear patient info and start a new case"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>New Case</span>
              </button>
            )}
          </div>
        )}
      </div>

      {!isSignedIn ? (
        <div className="p-3.5 rounded-lg bg-amber-50/90 border border-amber-300 text-xs text-amber-950 flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 shrink-0 text-amber-700" />
          <span>Please sign in to enter patient information and upload MRI scans.</span>
        </div>
      ) : patientCase && !isEditing ? (
        <div className="p-4 rounded-xl bg-emerald-50/75 border border-emerald-400/70 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-emerald-900 font-bold text-sm">
              <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
              <span>{patientCase.patient_name}</span>
              <span className="text-xs font-mono font-normal px-2 py-0.5 rounded bg-white/80 border border-emerald-300 text-emerald-900">
                {patientCase.patient_dob ? `DOB: ${patientCase.patient_dob} • ` : ''}
                {patientCase.patient_age} yrs • {patientCase.patient_gender}
              </span>
            </div>
            <span className="text-[11px] font-mono text-emerald-900 bg-white/80 px-2 py-0.5 rounded border border-emerald-300">
              Case ID: {patientCase.case_id}
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs text-slate-700 pt-1">
            {patientCase.patient_ref_id && (
              <div>
                <span className="font-semibold text-[#103B5C]">Patient ID:</span> {patientCase.patient_ref_id}
              </div>
            )}
            {patientCase.exam_date && (
              <div>
                <span className="font-semibold text-[#103B5C]">Exam Date:</span> {patientCase.exam_date}
              </div>
            )}
            {patientCase.referring_physician && (
              <div>
                <span className="font-semibold text-[#103B5C]">Referring Physician:</span> {patientCase.referring_physician}
              </div>
            )}
            {patientCase.clinical_indication && (
              <div className="sm:col-span-3">
                <span className="font-semibold text-[#103B5C]">Indication:</span> {patientCase.clinical_indication}
              </div>
            )}
          </div>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-3" noValidate>
          {serverError && (
            <div className="p-2.5 rounded-lg bg-red-50 border border-red-300 text-xs text-red-900 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 text-red-700" />
              <span>{serverError}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label htmlFor="nrai-case-patient-name" className="block text-xs font-bold text-[#103B5C] mb-1">
                Patient Name *
              </label>
              <input
                id="nrai-case-patient-name"
                type="text"
                value={form.patient_name}
                onChange={(e) => handleChange('patient_name', e.target.value)}
                placeholder="Enter patient full name"
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                maxLength={120}
                required
              />
              {errors.patient_name && <p className="text-xs text-red-700 mt-1">{errors.patient_name}</p>}
            </div>

            <div>
              <label htmlFor="nrai-case-patient-dob" className="block text-xs font-bold text-[#103B5C] mb-1">
                Date of Birth (DD/MM/YYYY) *
              </label>
              <div className="relative flex items-center">
                <input
                  id="nrai-case-patient-dob"
                  type="text"
                  inputMode="numeric"
                  value={form.patient_dob}
                  onChange={(e) => handleChange('patient_dob', e.target.value)}
                  placeholder="DD/MM/YYYY"
                  className="w-full pl-3 pr-9 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                  maxLength={10}
                  required
                />
                <input
                  ref={dobPickerRef}
                  type="date"
                  max={maxDobIso}
                  value={dobIsoValue}
                  onChange={(e) => {
                    const picked = parseStrictIsoDate(e.target.value);
                    if (picked) {
                      handleChange('patient_dob', formatDdMmYyyy(picked));
                    }
                  }}
                  className="sr-only"
                  tabIndex={-1}
                  aria-hidden="true"
                />
                <button
                  type="button"
                  onClick={() => {
                    if (dobPickerRef.current?.showPicker) {
                      dobPickerRef.current.showPicker();
                    } else {
                      dobPickerRef.current?.focus();
                      dobPickerRef.current?.click();
                    }
                  }}
                  className="absolute right-2 p-1 rounded text-[#103B5C] hover:bg-[#EBF8F6] cursor-pointer"
                  title="Select Date of Birth from calendar"
                  aria-label="Open Date of Birth calendar picker"
                >
                  <Calendar className="w-4 h-4" />
                </button>
              </div>
              {(errors.patient_dob || dobErrorLive) && (
                <p className="text-xs text-red-700 mt-1">{errors.patient_dob || dobErrorLive}</p>
              )}
            </div>

            <div>
              <label htmlFor="nrai-case-patient-age" className="block text-xs font-bold text-[#103B5C] mb-1">
                Age (Auto-calculated)
              </label>
              <input
                id="nrai-case-patient-age"
                type="text"
                readOnly
                aria-readonly="true"
                tabIndex={-1}
                value={computedAgeDisplay ? `${computedAgeDisplay} years` : ''}
                placeholder="Calculated from DOB"
                className="w-full px-3 py-2 rounded-lg bg-slate-100/90 border border-slate-300 text-sm text-slate-600 cursor-not-allowed select-none focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="nrai-case-patient-gender" className="block text-xs font-bold text-[#103B5C] mb-1">
                Gender *
              </label>
              <select
                id="nrai-case-patient-gender"
                value={form.patient_gender}
                onChange={(e) => handleChange('patient_gender', e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                required
              >
                <option value="">Select gender...</option>
                {GENDER_OPTIONS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
              {errors.patient_gender && <p className="text-xs text-red-700 mt-1">{errors.patient_gender}</p>}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label htmlFor="nrai-case-ref-id" className="block text-xs font-bold text-[#103B5C] mb-1">
                Patient ID / MRN (Optional)
              </label>
              <input
                id="nrai-case-ref-id"
                type="text"
                value={form.patient_ref_id}
                onChange={(e) => handleChange('patient_ref_id', e.target.value)}
                placeholder="e.g., MRN-2026-041"
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                maxLength={64}
              />
            </div>

            <div>
              <label htmlFor="nrai-case-exam-date" className="block text-xs font-bold text-[#103B5C] mb-1">
                Examination / Scan Date (Optional)
              </label>
              <input
                id="nrai-case-exam-date"
                type="date"
                value={form.exam_date}
                onChange={(e) => handleChange('exam_date', e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
              />
            </div>

            <div>
              <label htmlFor="nrai-case-ref-physician" className="block text-xs font-bold text-[#103B5C] mb-1">
                Referring Physician (Optional)
              </label>
              <input
                id="nrai-case-ref-physician"
                type="text"
                value={form.referring_physician}
                onChange={(e) => handleChange('referring_physician', e.target.value)}
                placeholder="e.g., Dr. A. Sharma"
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                maxLength={120}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="nrai-case-indication" className="block text-xs font-bold text-[#103B5C] mb-1">
                Clinical Indication / Symptoms (Optional)
              </label>
              <input
                id="nrai-case-indication"
                type="text"
                value={form.clinical_indication}
                onChange={(e) => handleChange('clinical_indication', e.target.value)}
                placeholder="e.g., Suspected glioma follow-up, persistent headache"
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                maxLength={300}
              />
            </div>

            <div>
              <label htmlFor="nrai-case-notes" className="block text-xs font-bold text-[#103B5C] mb-1">
                Clinical Notes (Optional)
              </label>
              <input
                id="nrai-case-notes"
                type="text"
                value={form.clinical_notes}
                onChange={(e) => handleChange('clinical_notes', e.target.value)}
                placeholder="Additional clinical context"
                className="w-full px-3 py-2 rounded-lg bg-white/85 border border-[#103B5C]/30 text-sm text-[#111827] focus:outline-none focus:border-[#399DBA]"
                maxLength={1000}
              />
            </div>
          </div>

          <div className="p-3 rounded-lg bg-[#EBF8F6]/90 border border-[#98D9CE] space-y-1.5">
            <label className="flex items-start gap-2.5 text-xs text-[#103B5C] cursor-pointer">
              <input
                type="checkbox"
                checked={form.consent_acknowledged}
                onChange={(e) => handleChange('consent_acknowledged', e.target.checked)}
                className="mt-0.5 accent-[#103B5C]"
              />
              <span>
                <strong className="inline-flex items-center gap-1">
                  <ShieldCheck className="w-3.5 h-3.5 text-[#399DBA]" />
                  Clinical Authorization Notice:
                </strong>{' '}
                I confirm clinical authorization to process this patient&apos;s neuroimaging scan for AI-assisted volumetric analysis and report generation. Patient records are bound strictly to my authenticated account.
              </span>
            </label>
            {errors.consent_acknowledged && (
              <p className="text-xs text-red-700 pl-6">{errors.consent_acknowledged}</p>
            )}
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-1">
            <button
              type="button"
              onClick={handleCancel}
              disabled={saving}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-bold bg-white/80 hover:bg-white text-slate-700 border border-slate-300 transition-colors cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
              <span>Cancel</span>
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-bold bg-[#103B5C] hover:bg-[#0d2e47] text-white transition-colors cursor-pointer disabled:opacity-60"
            >
              {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ArrowRight className="w-3.5 h-3.5" />}
              <span>{saving ? 'Saving...' : 'Save & Continue'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
