import React from 'react';
import ProfileCompletionIndicator from './ProfileCompletionIndicator';
import { composeLocationSummary, computeProfileCompletion } from './profileValidation';

export default function ProfileReviewSection({ values, errors }) {
  const completion = computeProfileCompletion(values);
  const fullDisplay = values.title ? `${values.title} ${values.full_name}` : values.full_name;
  const locationText = composeLocationSummary(values);
  const errorKeys = Object.keys(errors || {});

  return (
    <div className="space-y-3">
      <ProfileCompletionIndicator
        percent={completion.percent}
        label={`Profile Completion (${completion.filled}/${completion.total} required fields)`}
      />

      {errorKeys.length > 0 && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-700 text-xs text-red-800 space-y-1">
          <div className="font-bold">Please fix the following required fields before saving:</div>
          <ul className="list-disc pl-4">
            {errorKeys.map((k) => (
              <li key={k}>{errors[k]}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="nrai-profile-card space-y-1">
          <div className="font-bold text-[#103B5C] uppercase text-[10.5px] border-b border-slate-200 pb-1">
            Personal &amp; Professional Summary
          </div>
          <div><strong>Name:</strong> {fullDisplay || 'Not set'}</div>
          <div><strong>Role:</strong> {values.role || 'Not set'}</div>
          <div><strong>Designation:</strong> {values.designation || 'Not set'}</div>
          <div><strong>Specialization:</strong> {values.specialization || 'Not set'}</div>
          {values.department && <div><strong>Department:</strong> {values.department}</div>}
          {values.qualifications && <div><strong>Qualifications:</strong> {values.qualifications}</div>}
          {values.years_of_experience !== '' && values.years_of_experience !== null && (
            <div><strong>Experience:</strong> {values.years_of_experience} years</div>
          )}
          {values.medical_registration_number && (
            <div><strong>Reg. No. (Self-Reported):</strong> {values.medical_registration_number}</div>
          )}
        </div>

        <div className="nrai-profile-card space-y-1">
          <div className="font-bold text-[#103B5C] uppercase text-[10.5px] border-b border-slate-200 pb-1">
            Hospital / Institution Summary
          </div>
          <div><strong>Institution:</strong> {values.institution_name || 'Not set'}</div>
          <div><strong>Type:</strong> {values.institution_type || 'Not set'}</div>
          <div><strong>Location:</strong> {locationText || 'Not set'}</div>
          {values.institution_address && <div><strong>Address:</strong> {values.institution_address}</div>}
          {values.postal_code && <div><strong>Postal Code:</strong> {values.postal_code}</div>}
          {values.official_website && <div><strong>Website:</strong> {values.official_website}</div>}
        </div>
      </div>
    </div>
  );
}
