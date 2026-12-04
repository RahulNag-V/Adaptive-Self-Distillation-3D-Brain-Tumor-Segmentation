import React from 'react';

export default function ProfileCompletionIndicator({ percent = 0, loading = false, label = 'Profile Completion' }) {
  const pct = Math.max(0, Math.min(100, Number(percent) || 0));
  return (
    <div className="nrai-profile-card space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-bold text-[#103B5C]">{label}</span>
        <span className="font-bold text-[#0F766E]">
          {loading ? 'Syncing...' : `${pct}%${pct === 100 ? ' (Ready for Report Export)' : ''}`}
        </span>
      </div>
      <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden border border-[#111111]/30">
        <div
          className="h-full bg-[#0F766E] transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
