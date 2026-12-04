import React, { useState, useRef, useEffect } from 'react';
import {
  UserCheck,
  Settings,
  Shield,
  ShieldCheck,
  HelpCircle,
  LogOut,
  LogIn,
  ChevronDown,
  MoreVertical,
} from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import { cn } from '../../lib/utils';
import { useAuthentication } from '../../authentication/AuthenticationContext';
import { useClinicalProfile } from '../../profile/ProfileContext';
import ProfileAvatar from '../../profile/ProfileAvatar';

export interface ClinicalProfileDropdownProps {
  onNavigate?: (routeId: string) => void;
  className?: string;
}

export function ClinicalProfileDropdown({
  onNavigate,
  className,
}: ClinicalProfileDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const { isSignedIn, user, openAuthModal, signOut } = useAuthentication();
  const { profile, openProfileModal, openSecurityModal } = useClinicalProfile();

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    window.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      window.removeEventListener('keydown', handleKey);
    };
  }, []);

  if (!isSignedIn) {
    return (
      <div ref={containerRef} className={cn('relative flex items-center gap-1.5', className)}>
        <button
          type="button"
          onClick={() => openAuthModal()}
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white/80 hover:bg-[#E2F7F2] border border-[#111111] text-[#103B5C] text-xs font-bold shadow-xs transition-all cursor-pointer"
        >
          <LogIn className="w-3.5 h-3.5" />
          <span>Sign in / Create account</span>
        </button>

        <button
          type="button"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-expanded={isOpen}
          aria-haspopup="menu"
          aria-label="Open guest navigation menu"
          className="inline-flex items-center justify-center w-8 h-8 rounded-xl bg-white/80 hover:bg-[#E2F7F2] border border-[#111111] text-[#103B5C] shadow-xs transition-all cursor-pointer"
        >
          <MoreVertical className="w-3.5 h-3.5" />
        </button>

        <AnimatePresence>
          {isOpen && (
            <motion.div
              role="menu"
              initial={{ opacity: 0, y: -6, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -4, scale: 0.97 }}
              transition={{ duration: 0.14, ease: 'easeOut' }}
              className="absolute right-0 top-full mt-2 w-56 rounded-xl bg-[#F4FCFA] border border-[#111111] shadow-[0_12px_30px_rgba(9,43,71,0.20)] z-50 overflow-hidden text-xs"
              style={{ fontFamily: '"Times New Roman", Times, serif' }}
            >
              <div className="p-1.5 space-y-0.5">
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate?.('settings');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] transition-colors cursor-pointer"
                >
                  <Settings className="w-3.5 h-3.5 text-[#103B5C]" />
                  <span>Workstation Settings</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate?.('security');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] transition-colors cursor-pointer"
                >
                  <Shield className="w-3.5 h-3.5 text-[#103B5C]" />
                  <span>Privacy &amp; Security</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate?.('faq');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] transition-colors cursor-pointer"
                >
                  <HelpCircle className="w-3.5 h-3.5 text-[#103B5C]" />
                  <span>Help &amp; FAQ</span>
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  const displayName = profile?.display_name || profile?.full_name || user?.fullName || 'Account';

  return (
    <div ref={containerRef} className={cn('relative', className)}>
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-expanded={isOpen}
        aria-haspopup="menu"
        className="inline-flex items-center gap-2 px-2.5 py-1 rounded-xl bg-white/85 hover:bg-[#E2F7F2] border border-[#111111] text-[#103B5C] text-xs font-bold shadow-xs transition-all cursor-pointer"
      >
        <ProfileAvatar imageUrl={profile?.image_url || user?.imageUrl} name={displayName} size="sm" />
        <span className="max-w-[130px] truncate hidden sm:inline">{displayName}</span>
        <ChevronDown className={cn('w-3.5 h-3.5 transition-transform', isOpen && 'rotate-180')} />
      </button>

      {isOpen && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-64 rounded-xl bg-[#F4FCFA] border border-[#111111] shadow-[0_12px_30px_rgba(9,43,71,0.20)] z-50 overflow-hidden text-xs"
          style={{ fontFamily: '"Times New Roman", Times, serif' }}
        >
          <div className="p-3 bg-[#E2F7F2] border-b border-[#111111]/30">
            <div className="font-bold text-[#103B5C] truncate">{displayName}</div>
            <div className="text-[11px] text-slate-700 truncate">
              {profile?.designation || user?.email || 'Authenticated User'}
            </div>
          </div>

          <div className="p-1.5 space-y-0.5">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setIsOpen(false);
                openProfileModal();
              }}
              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-[#103B5C] font-bold hover:bg-[#E2F7F2] cursor-pointer"
            >
              <UserCheck className="w-3.5 h-3.5" />
              <span>Doctor &amp; Hospital Profile</span>
            </button>

            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setIsOpen(false);
                openSecurityModal();
              }}
              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-[#103B5C] font-bold hover:bg-[#E2F7F2] cursor-pointer"
            >
              <Shield className="w-3.5 h-3.5" />
              <span>Account Security</span>
            </button>

            {onNavigate && (
              <>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate('settings');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] cursor-pointer"
                >
                  <Settings className="w-3.5 h-3.5" />
                  <span>Workstation Settings</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate('security');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] cursor-pointer"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Privacy &amp; Security</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsOpen(false);
                    onNavigate('faq');
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-slate-800 hover:bg-[#E2F7F2] cursor-pointer"
                >
                  <HelpCircle className="w-3.5 h-3.5" />
                  <span>Help &amp; FAQ</span>
                </button>
              </>
            )}

            <div className="border-t border-[#111111]/20 my-1" />

            <button
              type="button"
              role="menuitem"
              onClick={async () => {
                setIsOpen(false);
                await signOut();
              }}
              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-red-700 font-bold hover:bg-red-50 cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Sign out</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
