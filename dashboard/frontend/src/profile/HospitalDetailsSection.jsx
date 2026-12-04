import React from 'react';
import { Building2, Globe } from 'lucide-react';

function InfoRow({ label, value }) {
  if (!value) return null;
  return (
    <div className="flex flex-col py-1 border-b border-slate-200 last:border-b-0">
      <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-600">{label}</span>
      <span className="text-xs font-bold text-[#111827] break-words">{value}</span>
    </div>
  );
}

export default function HospitalDetailsSection({ profile, hospitalLogoObjectUrl }) {
  return (
    <section className="nrai-profile-card space-y-2">
      <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-[#111111]/20">
        <div className="flex items-center gap-2">
          <Building2 className="w-4 h-4 text-[#103B5C]" />
          <h4 className="text-sm font-bold text-[#103B5C]">Hospital &amp; Institution Information</h4>
        </div>
        {hospitalLogoObjectUrl && (
          <img
            src={hospitalLogoObjectUrl}
            alt="Institution Logo"
            className="w-8 h-8 rounded object-contain border border-[#111111]/40 bg-white p-0.5"
          />
        )}
      </div>

      <div className="space-y-0.5">
        <InfoRow label="Hospital / Institution Name" value={profile?.institution_name || 'Not set'} />
        <InfoRow label="Institution Type" value={profile?.institution_type || 'Not set'} />
        <InfoRow label="Department" value={profile?.department} />
        <InfoRow label="Street Address" value={profile?.institution_address} />
        <InfoRow label="City" value={profile?.city} />
        <InfoRow label="State / Province" value={profile?.state} />
        <InfoRow label="Country" value={profile?.country} />
        <InfoRow label="Postal Code" value={profile?.postal_code} />
        <InfoRow label="Location Summary" value={profile?.institution_location} />
        {profile?.official_website && (
          <div className="flex flex-col py-1">
            <span className="text-[10.5px] font-bold uppercase tracking-wide text-slate-600">
              Official Website
            </span>
            <a
              href={profile.official_website}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs font-bold text-[#0F766E] hover:underline inline-flex items-center gap-1 break-all"
            >
              <Globe className="w-3 h-3 shrink-0" />
              <span>{profile.official_website}</span>
            </a>
          </div>
        )}
      </div>
    </section>
  );
}
