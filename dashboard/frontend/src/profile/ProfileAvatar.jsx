import React from 'react';

export function getInitials(name = '') {
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'U';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function ProfileAvatar({ imageUrl, name, size = 'md' }) {
  const sizeClass =
    size === 'lg'
      ? 'w-14 h-14 text-lg'
      : size === 'sm'
      ? 'w-7 h-7 text-xs'
      : 'w-10 h-10 text-sm';

  if (imageUrl) {
    return (
      <img
        src={imageUrl}
        alt={name || 'Account Avatar'}
        className={`${sizeClass} rounded-full object-cover border border-[#111111] shrink-0 bg-white`}
      />
    );
  }

  return (
    <div
      className={`${sizeClass} rounded-full border border-[#111111] bg-[#103B5C] text-white font-bold flex items-center justify-center shrink-0`}
      aria-hidden="true"
    >
      {getInitials(name)}
    </div>
  );
}
