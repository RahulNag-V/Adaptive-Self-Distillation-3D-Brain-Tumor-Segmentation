import React from 'react';
import { Stethoscope } from 'lucide-react';

function InfoRow({ label, value }) {
  if (!value && value !== 0) return null;
  return (
    <div className="flex flex-col py-1 border-b border-slate-200 last:border-b-0">
      <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-600">{label}</span>
      <span className="text-xs font-bold text-[#111827] break-words">{value}</span>
    </div>
  );
}

export default function ProfessionalDetailsSection({ profile, user }) {
  const fullName = profile?.display_name || profile?.full_name || user?.fullName;
  const expText =
    profile?.years_of_experience !== null && profile?.years_of_experience !== undefined
      ? `${profile.years_of_experience} ${profile.years_of_experience === 1 ? 'year' : 'years'}`
      : '';

  return (
    <section className="nrai-profile-card space-y-2">
      <div className="flex items-center gap-2 pb-1.5 border-b border-[#111111]/20">
        <Stethoscope className="w-4 h-4 text-[#103B5C]" />
        <h4 className="text-sm font-bold text-[#103B5C]">Professional Information</h4>
      </div>

      <div className="space-y-0.5">
        <InfoRow label="Full Name" value={fullName} />
        <InfoRow label="Professional Role" value={profile?.role || 'Not set'} />
        <InfoRow label="Designation" value={profile?.designation || 'Not set'} />
        <InfoRow label="Specialization / Field of Study" value={profile?.specialization || 'Not set'} />
        <InfoRow label="Department" value={profile?.department} />
        <InfoRow label="Qualifications (Self-Reported)" value={profile?.qualifications} />
        <InfoRow label="Years of Experience" value={expText} />
        <InfoRow
          label="Medical Registration No. (Self-Reported)"
          value={profile?.medical_registration_number}
        />
        <InfoRow label="Professional Email" value={profile?.email || user?.email} />
      </div>
    </section>
  );
}
