import React, { useState, useEffect, useRef } from 'react';
import { X, ArrowRight, ShieldCheck } from 'lucide-react';
import './reportExport.css';

const GENDER_OPTIONS = ['Female', 'Male', 'Other', 'Not disclosed'];

export default function PatientReportDetailsModal({ isOpen, onCancel, onContinue }) {
  const [patientName, setPatientName] = useState('');
  const [patientAge, setPatientAge] = useState('');
  const [patientGender, setPatientGender] = useState('');
  const [errors, setErrors] = useState({});
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isOpen) {
      setPatientName('');
      setPatientAge('');
      setPatientGender('');
      setErrors({});
      return;
    }
    setTimeout(() => closeBtnRef.current?.focus(), 30);
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onCancel();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onCancel]);

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    const nextErrors = {};
    const cleanName = patientName.trim();
    if (!cleanName) {
      nextErrors.patientName = 'Patient full name is required.';
    }
    const ageNum = Number(patientAge);
    if (patientAge.trim() === '' || Number.isNaN(ageNum) || !Number.isInteger(ageNum) || ageNum < 0 || ageNum > 130) {
      nextErrors.patientAge = 'Enter a valid whole age between 0 and 130 years.';
    }
    if (!GENDER_OPTIONS.includes(patientGender)) {
      nextErrors.patientGender = 'Please select a gender option.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    onContinue({
      patient_name: cleanName,
      patient_age: ageNum,
      patient_gender: patientGender,
    });
  };

  return (
    <div
      className="nrai-export-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel();
      }}
      role="presentation"
    >
      <div role="dialog" aria-modal="true" aria-labelledby="nrai-patient-modal-title" className="nrai-export-modal">
        <div className="nrai-export-header">
          <div>
            <h2 id="nrai-patient-modal-title" className="text-base font-bold text-[#103B5C]">
              Patient Information for Report
            </h2>
            <p className="text-xs text-slate-700">
              Kept in temporary memory only for this export — never stored or logged
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onCancel}
            className="nrai-auth-close"
            aria-label="Cancel patient details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="nrai-export-body space-y-4 text-sm">
          <div className="p-2.5 rounded-lg bg-[#E2F7F2] border border-[#111111]/40 text-xs text-[#103B5C] flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5 text-[#0F766E]" />
            <span>
              Privacy Notice: Patient details are cleared automatically when the export finishes, is cancelled, or you sign out.
            </span>
          </div>

          <div>
            <label htmlFor="nrai-pt-name" className="block text-xs font-bold text-[#103B5C] mb-1">
              Patient Full Name *
            </label>
            <input
              id="nrai-pt-name"
              type="text"
              value={patientName}
              onChange={(e) => {
                setPatientName(e.target.value);
                if (errors.patientName) setErrors((p) => ({ ...p, patientName: '' }));
              }}
              placeholder="Enter patient full name"
              className="nrai-profile-input"
              maxLength={120}
              required
            />
            {errors.patientName && <p className="text-xs text-red-700 mt-1">{errors.patientName}</p>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="nrai-pt-age" className="block text-xs font-bold text-[#103B5C] mb-1">
                Patient Age (Years) *
              </label>
              <input
                id="nrai-pt-age"
                type="number"
                min={0}
                max={130}
                step={1}
                value={patientAge}
                onChange={(e) => {
                  setPatientAge(e.target.value);
                  if (errors.patientAge) setErrors((p) => ({ ...p, patientAge: '' }));
                }}
                placeholder="e.g., 54"
                className="nrai-profile-input"
                required
              />
              {errors.patientAge && <p className="text-xs text-red-700 mt-1">{errors.patientAge}</p>}
            </div>

            <div>
              <label htmlFor="nrai-pt-gender" className="block text-xs font-bold text-[#103B5C] mb-1">
                Patient Gender *
              </label>
              <select
                id="nrai-pt-gender"
                value={patientGender}
                onChange={(e) => {
                  setPatientGender(e.target.value);
                  if (errors.patientGender) setErrors((p) => ({ ...p, patientGender: '' }));
                }}
                className="nrai-profile-input"
                required
              >
                <option value="">Select gender...</option>
                {GENDER_OPTIONS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
              {errors.patientGender && <p className="text-xs text-red-700 mt-1">{errors.patientGender}</p>}
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#111111]/20">
            <button
              type="button"
              onClick={onCancel}
              className="px-4 py-2 rounded-xl bg-white border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#103B5C] text-white border border-[#111111] text-xs font-bold hover:bg-[#0c2c45] cursor-pointer"
            >
              <span>Continue to Report Preview</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
