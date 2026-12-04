import React from 'react';
import { Shield, CheckCircle2, Mail } from 'lucide-react';
import ProfileAvatar from './ProfileAvatar';
import { TITLE_OPTIONS } from './profileValidation';

export default function PersonalInformationForm({
  values,
  errors,
  user,
  onChange,
  onManagePhoto,
}) {
  return (
    <div className="space-y-4">
      {/* Profile Photograph Row */}
      <div className="nrai-profile-card flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <ProfileAvatar imageUrl={user?.imageUrl} name={values.full_name || user?.fullName} size="lg" />
          <div>
            <div className="text-xs font-bold text-[#103B5C]">Account Profile Photograph</div>
            <p className="text-[11px] text-slate-600">
              Managed securely through your Clerk account (upload, replace, or remove).
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onManagePhoto}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-[#E2F7F2] shrink-0 cursor-pointer"
        >
          <Shield className="w-3.5 h-3.5" />
          <span>Change / Remove Photo</span>
        </button>
      </div>

      {/* Title & Full Name */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="sm:col-span-1">
          <label htmlFor="nrai-edit-title" className="block text-xs font-bold text-[#103B5C] mb-1">
            Title (Optional)
          </label>
          <select
            id="nrai-edit-title"
            value={values.title}
            onChange={(e) => onChange('title', e.target.value)}
            className="nrai-profile-input"
          >
            {TITLE_OPTIONS.map((opt) => (
              <option key={opt.label} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="sm:col-span-3">
          <label htmlFor="nrai-edit-fullname" className="block text-xs font-bold text-[#103B5C] mb-1">
            Full Name *
          </label>
          <input
            id="nrai-edit-fullname"
            type="text"
            value={values.full_name}
            onChange={(e) => onChange('full_name', e.target.value)}
            placeholder="Enter your full name"
            className="nrai-profile-input"
            required
          />
          {errors.full_name && <p className="text-xs text-red-700 mt-1">{errors.full_name}</p>}
        </div>
      </div>

      {/* Verified Account Email */}
      <div className="nrai-profile-card flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2 min-w-0">
          <Mail className="w-4 h-4 text-[#103B5C] shrink-0" />
          <span className="font-bold text-[#103B5C]">Account Email:</span>
          <span className="text-slate-700 truncate">{user?.email || 'Not available'}</span>
        </div>
        {user?.emailVerified && (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#E2F7F2] border border-[#111111]/40 text-[10px] font-bold text-[#0F766E]">
            <CheckCircle2 className="w-3 h-3" />
            Verified Email
          </span>
        )}
      </div>
    </div>
  );
}
