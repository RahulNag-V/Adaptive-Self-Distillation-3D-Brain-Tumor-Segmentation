import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
  Brain,
  ScanLine,
  Network,
  Cpu,
  Dna,
  Plus,
  Target,
  Sparkles,
  X,
  ShieldCheck,
} from 'lucide-react';

interface OrbitalNode {
  id: string;
  label: string;
  angleDeg: number;
  ring: 'inner' | 'outer';
  icon: React.ComponentType<{ className?: string }>;
}

const ORBITAL_NODES: OrbitalNode[] = [
  { id: 'brain', label: 'Human Brain', angleDeg: 0, ring: 'outer', icon: Brain },
  { id: 'mri', label: 'MRI Scan', angleDeg: 90, ring: 'outer', icon: ScanLine },
  { id: 'unetr', label: 'UNETR', angleDeg: 180, ring: 'outer', icon: Cpu },
  { id: 'seg', label: 'Segmentation', angleDeg: 270, ring: 'outer', icon: Target },
  { id: 'nn', label: 'Neural Net', angleDeg: 45, ring: 'inner', icon: Network },
  { id: 'dna', label: 'Genomics', angleDeg: 135, ring: 'inner', icon: Dna },
  { id: 'cross', label: 'Clinical Care', angleDeg: 225, ring: 'inner', icon: Plus },
  { id: 'ai', label: 'Medical AI', angleDeg: 315, ring: 'inner', icon: Sparkles },
];

export interface NexusNeuroAuthShellProps {
  mode?: 'signin' | 'signup';
  onClose: () => void;
  closeBtnRef?: React.RefObject<HTMLButtonElement | null>;
  authReason?: string;
  children: React.ReactNode;
}

function ParticleConnectionsCanvas({ paused }: { paused: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId = 0;
    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      canvas.width = parent.clientWidth;
      canvas.height = parent.clientHeight;
    };
    resize();
    window.addEventListener('resize', resize);

    const nodes = Array.from({ length: 22 }, (_, i) => ({
      x: ((i * 73) % 100) / 100,
      y: ((i * 41) % 100) / 100,
      vx: ((i % 2 === 0 ? 1 : -1) * (0.00025 + (i % 5) * 0.00006)),
      vy: ((i % 3 === 0 ? 1 : -1) * (0.00022 + (i % 4) * 0.00005)),
      r: 1.5 + (i % 3) * 0.7,
    }));

    const drawFrame = () => {
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      for (let i = 0; i < nodes.length; i += 1) {
        const n = nodes[i];
        if (!paused) {
          n.x += n.vx;
          n.y += n.vy;
          if (n.x < 0.04 || n.x > 0.96) n.vx *= -1;
          if (n.y < 0.04 || n.y > 0.96) n.vy *= -1;
        }
        const px = n.x * w;
        const py = n.y * h;

        for (let j = i + 1; j < nodes.length; j += 1) {
          const m = nodes[j];
          const mx = m.x * w;
          const my = m.y * h;
          const dist = Math.hypot(px - mx, py - my);
          if (dist < 115) {
            ctx.strokeStyle = `rgba(15, 118, 110, ${(1 - dist / 115) * 0.22})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(px, py);
            ctx.lineTo(mx, my);
            ctx.stroke();
          }
        }

        ctx.fillStyle = 'rgba(16, 59, 92, 0.35)';
        ctx.beginPath();
        ctx.arc(px, py, n.r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (!paused) {
        animId = window.requestAnimationFrame(drawFrame);
      }
    };

    drawFrame();
    return () => {
      window.removeEventListener('resize', resize);
      if (animId) window.cancelAnimationFrame(animId);
    };
  }, [paused]);

  return (
    <canvas
      ref={canvasRef}
      className="absolute inset-0 w-full h-full pointer-events-none"
      aria-hidden="true"
    />
  );
}

export function NexusNeuroAuthShell({
  mode = 'signin',
  onClose,
  closeBtnRef,
  authReason,
  children,
}: NexusNeuroAuthShellProps) {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const [parallax, setParallax] = useState({ x: 0, y: 0 });
  const isSignUp = mode === 'signup';

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (prefersReducedMotion) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
    const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    setParallax({ x: nx * 10, y: ny * 10 });
  };

  const handleMouseLeave = () => {
    setParallax({ x: 0, y: 0 });
  };

  return (
    <div
      className="nrai-nexus-shell"
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      {/* Interactive 3D Scientific Orbital Scene (Left on Sign In, Right on Sign Up; hidden on mobile) */}
      <div className={`${isSignUp ? 'nrai-nexus-left nrai-nexus-orbital-right md:order-2' : 'nrai-nexus-left md:order-1'} hidden md:flex`}>
        <ParticleConnectionsCanvas paused={prefersReducedMotion} />

        {/* Subtle Mint Glass Grid Backdrop */}
        <div className="relative z-10 flex flex-col justify-between h-full w-full p-7">
          {/* Top Badge */}
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/85 border border-[#111111] text-[11px] font-bold text-[#103B5C]">
              <ShieldCheck className="w-3.5 h-3.5 text-[#0F766E]" />
              <span>Secure Healthcare Workspace</span>
            </span>
          </div>

          {/* Center 3D Orbital Assembly */}
          <div
            className="relative mx-auto my-4 w-[310px] h-[310px] flex items-center justify-center transition-transform duration-200 ease-out"
            style={{
              transform: prefersReducedMotion
                ? undefined
                : `perspective(900px) rotateY(${parallax.x * 0.6}deg) rotateX(${-parallax.y * 0.6}deg)`,
            }}
          >
            {/* Outer Counter-Clockwise Orbital Ring */}
            <motion.div
              className="absolute inset-0 rounded-full border border-[#103B5C]/30"
              animate={prefersReducedMotion ? undefined : { rotate: -360 }}
              transition={
                prefersReducedMotion
                  ? undefined
                  : { duration: 42, repeat: Infinity, ease: 'linear' }
              }
            >
              {ORBITAL_NODES.filter((n) => n.ring === 'outer').map((node) => {
                const Icon = node.icon;
                const rad = (node.angleDeg * Math.PI) / 180;
                const r = 155;
                const cx = 155 + Math.cos(rad) * r;
                const cy = 155 + Math.sin(rad) * r;
                return (
                  <motion.div
                    key={node.id}
                    className="absolute -translate-x-1/2 -translate-y-1/2"
                    style={{ left: cx, top: cy }}
                    animate={prefersReducedMotion ? undefined : { rotate: 360 }}
                    transition={
                      prefersReducedMotion
                        ? undefined
                        : { duration: 42, repeat: Infinity, ease: 'linear' }
                    }
                  >
                    <div
                      title={node.label}
                      className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-full bg-white/95 border border-[#111111] shadow-xs text-[10.5px] font-bold text-[#103B5C] whitespace-nowrap"
                    >
                      <Icon className="w-3.5 h-3.5 text-[#0F766E] shrink-0" />
                      <span>{node.label}</span>
                    </div>
                  </motion.div>
                );
              })}
            </motion.div>

            {/* Inner Clockwise Orbital Ring */}
            <motion.div
              className="absolute inset-[52px] rounded-full border border-dashed border-[#0F766E]/45"
              animate={prefersReducedMotion ? undefined : { rotate: 360 }}
              transition={
                prefersReducedMotion
                  ? undefined
                  : { duration: 28, repeat: Infinity, ease: 'linear' }
              }
            >
              {ORBITAL_NODES.filter((n) => n.ring === 'inner').map((node) => {
                const Icon = node.icon;
                const rad = (node.angleDeg * Math.PI) / 180;
                const r = 103;
                const cx = 103 + Math.cos(rad) * r;
                const cy = 103 + Math.sin(rad) * r;
                return (
                  <motion.div
                    key={node.id}
                    className="absolute -translate-x-1/2 -translate-y-1/2"
                    style={{ left: cx, top: cy }}
                    animate={prefersReducedMotion ? undefined : { rotate: -360 }}
                    transition={
                      prefersReducedMotion
                        ? undefined
                        : { duration: 28, repeat: Infinity, ease: 'linear' }
                    }
                  >
                    <div
                      title={node.label}
                      className="w-8 h-8 rounded-full bg-[#E2F7F2] border border-[#111111] flex items-center justify-center shadow-xs"
                    >
                      <Icon className="w-4 h-4 text-[#103B5C]" />
                    </div>
                  </motion.div>
                );
              })}
            </motion.div>

            {/* Center Neuro Resonence AI Logo Medallion */}
            <div
              className="relative z-10 w-24 h-24 rounded-full bg-white border border-[#111111] shadow-[0_8px_24px_rgba(16,59,92,0.18)] flex items-center justify-center p-3"
              style={{
                transform: prefersReducedMotion
                  ? undefined
                  : `translate3d(${parallax.x * 0.45}px, ${parallax.y * 0.45}px, 0)`,
              }}
            >
              <img
                src="/nrai-logo.png"
                alt="Neuro Resonence AI Logo"
                className="w-full h-full object-contain"
              />
            </div>
          </div>

          {/* Orbital Panel Branding Copy */}
          <div className="space-y-1.5 bg-white/80 backdrop-blur-xs border border-[#111111] rounded-xl p-4">
            <div className="text-[11px] font-bold uppercase tracking-widest text-[#0F766E]">
              {isSignUp ? 'YOUR RESEARCH JOURNEY BEGINS HERE' : 'AI-POWERED NEUROIMAGING'}
            </div>
            <div className="text-lg font-bold text-[#103B5C] leading-snug">
              {isSignUp ? 'Connect. Discover. Advance.' : 'Intelligence. Precision. Discovery.'}
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">
              {isSignUp
                ? 'Join a professional research workspace dedicated to AI-powered neuroimaging and brain tumor segmentation.'
                : 'Advancing brain tumor segmentation through artificial intelligence and medical visualization.'}
            </p>
          </div>
        </div>
      </div>

      {/* Real Clerk Authentication Interface (Right on Sign In, Left on Sign Up) */}
      <div className={`nrai-nexus-right ${isSignUp ? 'md:order-1' : 'md:order-2'}`}>
        <div className="nrai-auth-header">
          <div className="flex items-center gap-2.5 min-w-0">
            <img
              src="/nrai-logo.png"
              alt="Neuro Resonence AI Logo"
              className="w-8 h-8 object-contain shrink-0 md:hidden"
            />
            <div className="min-w-0">
              <h2 id="nrai-auth-modal-title" className="text-base font-bold text-[#103B5C] leading-tight">
                Neuro Resonence AI
              </h2>
              <p className="text-xs text-slate-700 truncate">
                Secure Healthcare Workspace
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            className="nrai-auth-close shrink-0"
            aria-label="Close authentication modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {authReason && <div className="nrai-auth-reason">{authReason}</div>}

        <div className="nrai-auth-body">{children}</div>
      </div>
    </div>
  );
}

export default NexusNeuroAuthShell;
