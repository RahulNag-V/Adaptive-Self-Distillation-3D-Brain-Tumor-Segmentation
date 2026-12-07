import React, { useState, useEffect } from 'react';
import WorkspaceMenu from './WorkspaceMenu';
import { MenuToggleButton } from '../ui/curved-menu';
import { useNeuroAssistant } from '../../context/NeuroAssistantContext';

const PAGE_CONFIG = {
  viewer: {
    title: '3D Workspace',
    description: 'Interactive MRI Visualization & Tumor Segmentation',
    badge: 'Stage 3 UNETR',
  },
  upload: {
    title: 'AI Segmentation',
    description: 'Multimodal NIfTI Scan Ingestion & MONAI UNETR Pipeline',
    badge: 'UNETR 3D',
  },
  results: {
    title: 'Analysis Results',
    description: 'Quantitative Dice & HD95 Volumetric Validation Metrics',
    badge: 'Stage 3 Cohort',
  },
  classify: {
    title: '2D Pathology',
    description: 'Histopathological Slice Classification & Probabilities',
    badge: 'EfficientNet',
  },
  reports: {
    title: 'Clinical Reports',
    description: 'Sub-Compartment Volumetrics & Print-Ready Export',
    badge: 'Report',
  },
  models: {
    title: 'Model Lab',
    description: 'Stage 1–3 Progression & ViT Self-Distillation Lab',
    badge: 'ViT-B/16',
  },
  analytics: {
    title: 'Training Dynamics',
    description: 'Multi-Objective Loss Curves & Convergence Progress',
    badge: '30 Additional Epochs',
  },
  adaptive: {
    title: 'Adaptive Learning',
    description: 'Continual Distillation & Human-in-the-Loop Review Queue',
    badge: 'Active Queue',
  },
  settings: {
    title: 'Workstation Settings',
    description: 'Display Preferences & System Config',
    badge: 'Settings',
  },
  about: {
    title: 'Methodology & Viva',
    description: 'MONAI UNETR ViT, EMA Loss Balancing & 1,251 BraTS Cohort',
    badge: 'Research',
  },
  faq: {
    title: 'Frequently Asked Questions',
    description: 'Clinical Workflow, Architecture & Research Answers',
    badge: 'Documentation',
  },
  security: {
    title: 'Privacy & Clinical Security',
    description: 'Data Protection, Zero-Cloud PHI & Governance Policy',
    badge: 'Security',
  },
  privacy: {
    title: 'Privacy & Clinical Security',
    description: 'Data Protection, Zero-Cloud PHI & Governance Policy',
    badge: 'Security',
  },
};

export default function WorkspaceNavbar({ activeTab = 'viewer', onNavigate }) {
  const { setIsMenuOpen } = useNeuroAssistant();
  const [isWorkspaceMenuOpen, setIsWorkspaceMenuOpen] = useState(false);
  const [isScrolled, setIsScrolled] = useState(false);

  useEffect(() => {
    setIsMenuOpen(isWorkspaceMenuOpen);
    return () => setIsMenuOpen(false);
  }, [isWorkspaceMenuOpen, setIsMenuOpen]);
  const [isWorkspaceFullscreen, setIsWorkspaceFullscreen] = useState(() => {
    if (typeof document !== 'undefined') {
      return document.body.classList.contains('workspace-fullscreen-active');
    }
    return false;
  });

  // Hide navbar in fullscreen workspace mode
  useEffect(() => {
    if (typeof document === 'undefined') return;

    const checkFullscreen = () => {
      setIsWorkspaceFullscreen(document.body.classList.contains('workspace-fullscreen-active'));
    };
    const handleFsEvent = (e) => {
      setIsWorkspaceFullscreen(!!e.detail?.isFullscreen);
    };

    window.addEventListener('workspace-fullscreen-change', handleFsEvent);
    const observer = new MutationObserver(checkFullscreen);
    observer.observe(document.body, { attributes: true, attributeFilter: ['class'] });

    return () => {
      window.removeEventListener('workspace-fullscreen-change', handleFsEvent);
      observer.disconnect();
    };
  }, []);

  // Permanently stuck in place; track scroll only to subtly enhance frosted glass surface over passing content
  useEffect(() => {
    const scrollContainer = document.getElementById('neurovision-main-scroll');

    const handleScroll = () => {
      const currentScrollY = scrollContainer ? scrollContainer.scrollTop : window.scrollY;
      setIsScrolled(currentScrollY > 10);
    };

    if (scrollContainer) {
      scrollContainer.addEventListener('scroll', handleScroll, { passive: true });
    }
    window.addEventListener('scroll', handleScroll, { passive: true });
    handleScroll();

    return () => {
      if (scrollContainer) {
        scrollContainer.removeEventListener('scroll', handleScroll);
      }
      window.removeEventListener('scroll', handleScroll);
    };
  }, [activeTab]);

  const config = PAGE_CONFIG[activeTab] || PAGE_CONFIG.viewer;

  if (isWorkspaceFullscreen) {
    return null;
  }

  return (
    <>
      <header
        className={`h-14 apple-glass-navbar print:hidden ${isScrolled ? 'scrolled' : ''} px-3 sm:px-4 lg:px-6 flex items-center justify-between shrink-0 select-none z-[60] relative`}
      >
        {/* ZONE 1: LEFT — Existing Neuro Resonence AI Logo and Name */}
        <div className="flex items-center gap-2.5 min-w-0 z-10">
          <button
            type="button"
            onClick={() => onNavigate && onNavigate('overview')}
            className="flex items-center gap-2.5 p-1 rounded-xl hover:bg-black/5 transition-all cursor-pointer group"
            title="Return to Neuro Resonence AI Homepage"
          >
            <img
              src="/nrai-logo.png"
              alt="Neuro Resonence AI Logo"
              className="w-8 h-8 object-contain filter drop-shadow-[0_0_6px_rgba(16,59,92,0.25)] group-hover:scale-105 transition-transform shrink-0"
            />
            <div className="text-left">
              <div className="font-bold text-sm tracking-tight text-[#103B5C] flex items-center leading-none">
                <span>Neuro Resonence</span>
                <span className="text-[#FF3030] font-black ml-1">AI</span>
              </div>
              <span className="text-[10px] text-[#64748B] font-mono hidden sm:block tracking-wider uppercase">
                Medical AI Workstation
              </span>
            </div>
          </button>
        </div>

        {/* ZONE 2: CENTER — Placed precisely in the center of the application */}
        <div className="hidden sm:flex sm:absolute sm:left-1/2 sm:-translate-x-1/2 flex-col items-center justify-center text-center px-2 pointer-events-none z-10 max-w-[44vw] md:max-w-[50vw]">
          <div className="flex items-center gap-2 pointer-events-auto">
            <span className="w-2 h-2 rounded-full bg-[#103B5C] animate-pulse shrink-0" />
            <span className="text-sm sm:text-base font-bold text-[#103B5C] tracking-tight truncate">
              {config.title}
            </span>
            <span className="text-[10px] font-mono px-2 py-0.2 rounded-full bg-white/60 border border-[#111111]/20 text-[#103B5C] font-semibold hidden md:inline-block shrink-0">
              {config.badge}
            </span>
          </div>
          <p className="text-[11px] text-[#334155] font-mono truncate hidden sm:block pointer-events-auto">
            {config.description}
          </p>
        </div>

        {/* ZONE 3: RIGHT — Workspace Navigation Menu */}
        <div className="flex items-center gap-2 shrink-0 z-10 ml-auto">
          {/* Menu — animated hamburger into close (X) icon */}
          <MenuToggleButton
            isOpen={isWorkspaceMenuOpen}
            onClick={() => setIsWorkspaceMenuOpen((prev) => !prev)}
          />
        </div>
      </header>

      {/* Workspace Navigation Menu (Replaces old sidebar across all pages) */}
      <WorkspaceMenu
        isOpen={isWorkspaceMenuOpen}
        onClose={() => setIsWorkspaceMenuOpen(false)}
        activeTab={activeTab}
        onNavigate={onNavigate}
      />
    </>
  );
}
