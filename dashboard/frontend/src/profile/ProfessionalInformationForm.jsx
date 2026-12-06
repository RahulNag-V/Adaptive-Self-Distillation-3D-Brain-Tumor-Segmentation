import React from 'react';
import { PROFESSIONAL_ROLES, isClinicalPractitionerRole } from './profileValidation';

export default function ProfessionalInformationForm({ values, errors, onChange }) {
  const showMedicalReg = isClinicalPractitionerRole(values.role);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="nrai-edit-role" className="block text-xs font-bold text-[#103B5C] mb-1">
            Professional Role *
          </label>
          <select
            id="nrai-edit-role"
            value={values.role}
            onChange={(e) => onChange('role', e.target.value)}
            className="nrai-profile-input"
            required
          >
            <option value="">Select role...</option>
            {PROFESSIONAL_ROLES.map((role) => (
              <option key={role} value={role}>
                {role}
              </option>
            ))}
          </select>
          {errors.role && <p className="text-xs text-red-700 mt-1">{errors.role}</p>}
        </div>

        <div>
          <label htmlFor="nrai-edit-designation" className="block text-xs font-bold text-[#103B5C] mb-1">
            Designation {showMedicalReg ? '*' : '(Optional)'}
          </label>
          <input
            id="nrai-edit-designation"
            type="text"
            value={values.designation}
            onChange={(e) => onChange('designation', e.target.value)}
            placeholder={
              showMedicalReg
                ? 'e.g., Consultant Neuroradiologist'
                : 'e.g., Graduate Researcher / Student / Analyst'
            }
            className="nrai-profile-input"
            required={showMedicalReg}
          />
          {errors.designation && <p className="text-xs text-red-700 mt-1">{errors.designation}</p>}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="nrai-edit-spec" className="block text-xs font-bold text-[#103B5C] mb-1">
            Medical Specialization / Field of Study {showMedicalReg ? '*' : '(Optional)'}
          </label>
          <input
            id="nrai-edit-spec"
            type="text"
            value={values.specialization}
            onChange={(e) => onChange('specialization', e.target.value)}
            placeholder="e.g., Neuroradiology / Medical AI"
            className="nrai-profile-input"
            required={showMedicalReg}
          />
          {errors.specialization && <p className="text-xs text-red-700 mt-1">{errors.specialization}</p>}
        </div>

        <div>
          <label htmlFor="nrai-edit-dept" className="block text-xs font-bold text-[#103B5C] mb-1">
            Department (Optional)
          </label>
          <input
            id="nrai-edit-dept"
            type="text"
            value={values.department}
            onChange={(e) => onChange('department', e.target.value)}
            placeholder="e.g., Department of Radiology"
            className="nrai-profile-input"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="nrai-edit-qual" className="block text-xs font-bold text-[#103B5C] mb-1">
            Qualifications (Optional, Self-Reported)
          </label>
          <input
            id="nrai-edit-qual"
            type="text"
            value={values.qualifications}
            onChange={(e) => onChange('qualifications', e.target.value)}
            placeholder="e.g., MBBS, MD / M.Tech"
            className="nrai-profile-input"
          />
        </div>

        <div>
          <label htmlFor="nrai-edit-exp" className="block text-xs font-bold text-[#103B5C] mb-1">
            Years of Experience (Optional)
          </label>
          <input
            id="nrai-edit-exp"
            type="number"
            min={0}
            max={80}
            step={1}
            value={values.years_of_experience}
            onChange={(e) => onChange('years_of_experience', e.target.value)}
            placeholder="e.g., 5"
            className="nrai-profile-input"
          />
          {errors.years_of_experience && (
            <p className="text-xs text-red-700 mt-1">{errors.years_of_experience}</p>
          )}
        </div>
      </div>

      {showMedicalReg && (
        <div>
          <label htmlFor="nrai-edit-reg" className="block text-xs font-bold text-[#103B5C] mb-1">
            Medical Registration Number (Optional, Self-Reported)
          </label>
          <input
            id="nrai-edit-reg"
            type="text"
            value={values.medical_registration_number}
            onChange={(e) => onChange('medical_registration_number', e.target.value)}
            placeholder="Self-reported registration number (not independently verified)"
            className="nrai-profile-input"
          />
        </div>
      )}
    </div>
  );
}
