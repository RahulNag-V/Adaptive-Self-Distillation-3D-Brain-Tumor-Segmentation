import React from 'react';
import { Mail, CheckCircle2 } from 'lucide-react';
import ProfileAvatar from './ProfileAvatar';

export default function ProfessionalIdentityCard({ user, profile }) {
  const displayName = profile?.display_name || profile?.full_name || user?.fullName || 'Authenticated User';
  const designation = profile?.designation || 'Designation not yet set';
  const specialization = profile?.specialization || '';
  const email = profile?.email || user?.email || 'No email';
  const emailVerified = Boolean(profile?.email_verified ?? user?.emailVerified);

  return (
    <div className="nrai-profile-card flex flex-col sm:flex-row sm:items-center gap-4">
      <ProfileAvatar
        imageUrl={profile?.image_url || user?.imageUrl}
        name={displayName}
        size="lg"
      />
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-lg font-bold text-[#103B5C] leading-snug truncate">
            {displayName}
          </h3>
          {emailVerified && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#E2F7F2] border border-[#111111]/40 text-[10px] font-bold text-[#0F766E]">
              <CheckCircle2 className="w-3 h-3" />
              Verified Account Email
            </span>
          )}
          <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-slate-100 border border-[#111111]/30 text-[10px] font-bold text-slate-700">
            Self-Reported Qualifications
          </span>
        </div>

        <div className="text-xs font-bold text-[#111827]">
          {designation}
          {specialization ? ` — ${specialization}` : ''}
        </div>

        <div className="text-xs text-slate-700 flex items-center gap-1.5 truncate">
          <Mail className="w-3.5 h-3.5 shrink-0 text-[#103B5C]" />
          <span className="truncate">{email}</span>
        </div>
      </div>
    </div>
  );
}
