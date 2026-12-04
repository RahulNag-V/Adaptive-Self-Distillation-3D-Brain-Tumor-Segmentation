import React from 'react';
import { ShieldAlert, Lock, AlertTriangle } from 'lucide-react';

const RING_RADIUS = 22;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

export default function LoginSecurityBanner({
  attempts,
  serverLocked,
  isCooldownActive,
  formattedTime,
  progressRatio,
}) {
  if (!isCooldownActive && !serverLocked && attempts <= 0) {
    return null;
  }

  if (isCooldownActive) {
    const dashOffset = RING_CIRCUMFERENCE * (1 - progressRatio);

    return (
      <div
        role="alert"
        aria-live="polite"
        className="mb-3 rounded-[10px] border border-[#111111] bg-[#F4FCFA] p-3 text-[#103B5C]"
        style={{ fontFamily: '"Times New Roman", Times, serif' }}
      >
        <div className="flex items-center gap-3">
          {/* Circular Animated Mint Countdown Timer */}
          <div className="relative flex items-center justify-center shrink-0 w-[56px] h-[56px]">
            <svg className="w-[56px] h-[56px] -rotate-90" viewBox="0 0 56 56" aria-hidden="true">
              <circle
                cx="28"
                cy="28"
                r={RING_RADIUS}
                fill="#E6F6F2"
                stroke="#B8E5DC"
                strokeWidth="4"
              />
              <circle
                cx="28"
                cy="28"
                r={RING_RADIUS}
                fill="none"
                stroke="#0F766E"
                strokeWidth="4"
                strokeLinecap="round"
                strokeDasharray={RING_CIRCUMFERENCE}
                strokeDashoffset={dashOffset}
                style={{ transition: 'stroke-dashoffset 220ms linear' }}
              />
            </svg>
            <span className="absolute text-[12px] font-bold tabular-nums text-[#103B5C]">
              {formattedTime}
            </span>
          </div>

          <div className="min-w-0 flex-1 space-y-1">
            <div className="flex items-center gap-1.5 text-amber-900">
              <Lock className="w-3.5 h-3.5 shrink-0 text-amber-700" />
              <h4 className="text-[13px] font-bold leading-tight">
                Too Many Failed Login Attempts
              </h4>
            </div>
            <p className="text-[11.5px] leading-snug text-[#25313D]">
              For your account&apos;s security, password sign-in has been temporarily restricted. Please try again after the cooldown period.
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (serverLocked) {
    return (
      <div
        role="alert"
        aria-live="polite"
        className="mb-3 rounded-[10px] border border-amber-500 bg-amber-50 px-3 py-2 text-amber-950 flex items-start gap-2"
        style={{ fontFamily: '"Times New Roman", Times, serif' }}
      >
        <ShieldAlert className="w-4 h-4 shrink-0 text-amber-700 mt-0.5" />
        <p className="text-[12px] font-semibold leading-snug">
          Account temporarily locked by Clerk security policy. Please wait for the server lockout period to expire or use password reset.
        </p>
      </div>
    );
  }

  const warningText =
    attempts === 2
      ? 'Warning: 1 attempt remaining before temporary lockout.'
      : 'Incorrect password. Please verify your credentials and try again.';

  return (
    <div
      role="status"
      aria-live="polite"
      className="mb-3 rounded-[10px] border border-amber-400 bg-amber-50 px-3 py-2 text-amber-950 flex items-start gap-2"
      style={{ fontFamily: '"Times New Roman", Times, serif' }}
    >
      <AlertTriangle className="w-4 h-4 shrink-0 text-amber-700 mt-0.5" />
      <p className="text-[12px] font-semibold leading-snug">{warningText}</p>
    </div>
  );
}
