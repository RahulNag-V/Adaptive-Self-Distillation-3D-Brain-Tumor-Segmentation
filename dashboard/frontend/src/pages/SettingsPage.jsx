import React, { useState, useEffect } from 'react';
import { 
  Settings, 
  Sliders, 
  Monitor, 
  Cpu, 
  CheckCircle2, 
  AlertCircle, 
  RotateCcw, 
  Sparkles,
  Eye,
  Layers,
  ChevronRight,
  ShieldCheck,
  Activity,
  HardDrive,
  Info
} from 'lucide-react';
import { useServerStatus } from '../hooks/useServerStatus';
import { VERIFIED_STAGE3_MODEL } from '../utils/verifiedModelStats';
import { API_BASE_URL } from '../api/client';
import { useAuthentication } from '../authentication/AuthenticationContext';
import {
  DEFAULT_WORKSTATION_SETTINGS,
  loadWorkstationSettings,
  saveWorkstationSettings,
  resetWorkstationSettings,
} from '../utils/workstationSettings';

export default function SettingsPage({ onNavigate }) {
  const { status: serverStatus, modelUnavailable, healthData, readyData } = useServerStatus();
  const { user } = useAuthentication();
  const userId = user?.id || null;

  const [prefs, setPrefs] = useState(() => loadWorkstationSettings(userId));
  const [savedNotice, setSavedNotice] = useState('');

  useEffect(() => {
    setPrefs(loadWorkstationSettings(userId));
  }, [userId]);

  const updatePref = (key, value) => {
    setPrefs((prev) => {
      const next = saveWorkstationSettings(userId, { ...prev, [key]: value });
      return next;
    });
    setSavedNotice('Saved');
  };

  const handleResetSettings = () => {
    const defaults = resetWorkstationSettings(userId);
    setPrefs(defaults);
    setSavedNotice('Defaults restored');
  };

  const crosshairVisible = prefs.crosshairVisible;
  const sliceStep = prefs.sliceStep;
  const defaultOpacity = prefs.defaultOpacity;
  const telemetry = readyData?.telemetry || null;

  return (
    <div className="max-w-7xl mx-auto p-4 sm:p-6 lg:p-10 space-y-8 animate-fadeIn text-[#111827]">
      {/* 1. HEADER */}
      <section className="card-transparent rounded-2xl p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#111111]/20 pb-5">
          <div className="flex items-center gap-3.5">
            <div className="p-2.5 rounded-xl bg-white/20 border border-[#111111]/30 text-[#103B5C] shadow-inner">
              <Settings className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider font-bold bg-white/20 text-[#103B5C] border border-[#111111]/30">
                  Workstation Configuration
                </span>
                <span className="text-xs text-slate-700 font-mono">System Preferences &amp; Telemetry</span>
              </div>
              <h1 className="text-xl sm:text-2xl font-bold text-[#103B5C] tracking-tight mt-1">
                Workstation Preferences &amp; Interaction Controls
              </h1>
              <p className="text-xs text-slate-700 mt-0.5">
                Configure 3D MPR multiplanar visualization, rendering defaults, and runtime parameters.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="px-3 py-1.5 rounded-xl bg-white/20 border border-[#111111] text-[11px] font-mono text-[#103B5C] font-semibold shadow-xs">
              {healthData?.version || VERIFIED_STAGE3_MODEL.version} • Research Workstation
            </span>
          </div>
        </div>
      </section>

      {/* 2. TWO-COLUMN PREFERENCE GRID: RENDERING, TELEMETRY */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">

        {/* PANEL B: WORKSTATION RENDERING PREFERENCES */}
        <div className="card-transparent rounded-2xl p-6 space-y-5">
          <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
            <div className="flex items-center gap-2">
              <Monitor className="w-4 h-4 text-[#103B5C]" />
              <h2 className="text-sm font-bold text-[#103B5C]">Rendering &amp; MPR Display</h2>
            </div>
            <div className="flex items-center gap-2">
              {savedNotice && (
                <span className="text-[10px] font-mono text-emerald-900 bg-emerald-100 border border-emerald-700/30 px-2 py-0.5 rounded">
                  {savedNotice}
                </span>
              )}
              <button
                type="button"
                onClick={handleResetSettings}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/30 hover:bg-white/60 border border-[#111111]/40 text-[11px] font-mono font-bold text-[#103B5C] cursor-pointer transition-colors"
                title="Restore default workstation preferences"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Reset Settings</span>
              </button>
            </div>
          </div>

          <div className="space-y-5 font-mono text-xs">
            {/* Slice step slider */}
            <div className="space-y-2 p-3.5 rounded-xl bg-white/20 border border-[#111111]/30">
              <div className="flex justify-between text-slate-700 text-[11px]">
                <label htmlFor="settings-slice-step" className="font-sans font-bold text-[#103B5C]">Slice Navigation Step:</label>
                <span className="text-[#103B5C] font-bold font-mono">{sliceStep} slices</span>
              </div>
              <input
                id="settings-slice-step"
                type="range"
                min="1"
                max="10"
                step="1"
                value={sliceStep}
                onChange={(e) => updatePref('sliceStep', parseInt(e.target.value, 10))}
                className="w-full accent-[#103B5C] cursor-pointer bg-slate-300 h-2 rounded-lg"
              />
              <div className="flex justify-between text-[10px] text-slate-600 font-sans">
                <span>1 slice (fine)</span>
                <span>10 slices (fast)</span>
              </div>
            </div>

            {/* Default opacity slider */}
            <div className="space-y-2 p-3.5 rounded-xl bg-white/20 border border-[#111111]/30">
              <div className="flex justify-between text-slate-700 text-[11px]">
                <label htmlFor="settings-default-opacity" className="font-sans font-bold text-[#103B5C]">Segmentation Mask Opacity:</label>
                <span className="text-[#103B5C] font-bold font-mono">{defaultOpacity}%</span>
              </div>
              <input
                id="settings-default-opacity"
                type="range"
                min="10"
                max="100"
                step="5"
                value={defaultOpacity}
                onChange={(e) => updatePref('defaultOpacity', parseInt(e.target.value, 10))}
                className="w-full accent-[#103B5C] cursor-pointer bg-slate-300 h-2 rounded-lg"
              />
              <div className="flex justify-between text-[10px] text-slate-600 font-sans">
                <span>10% (translucent)</span>
                <span>100% (opaque)</span>
              </div>
            </div>

            {/* Crosshair toggle */}
            <div className="p-3.5 rounded-xl bg-white/20 border border-[#111111]/30 flex items-center justify-between hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div>
                <span className="font-sans font-bold text-[#103B5C] block">Synchronized Orthogonal Crosshairs</span>
                <span className="font-sans text-[11px] text-slate-600">Display planar intersection guides on 2D slices</span>
              </div>
              <button
                type="button"
                aria-pressed={crosshairVisible}
                onClick={() => updatePref('crosshairVisible', !crosshairVisible)}
                className={`px-3 py-1 rounded-full font-mono text-xs font-bold border border-[#111111] transition-all cursor-pointer ${
                  crosshairVisible
                    ? 'bg-[#103B5C] hover:bg-[#0c2c45] text-white shadow-xs'
                    : 'bg-white/20 text-slate-700'
                }`}
              >
                {crosshairVisible ? 'VISIBLE' : 'HIDDEN'}
              </button>
            </div>
          </div>
        </div>

        {/* PANEL C: HARDWARE & MODEL BACKEND SPECIFICATIONS (READ-ONLY TELEMETRY) */}
        <div className="card-transparent rounded-2xl p-6 space-y-5">
          <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#103B5C]" />
              <h2 className="text-sm font-bold text-[#103B5C]">Hardware &amp; Model Engine Telemetry</h2>
            </div>
            <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border border-[#111111] ${
              serverStatus === 'ready'
                ? 'bg-emerald-200 text-emerald-950'
                : modelUnavailable
                  ? 'bg-red-200 text-red-950'
                  : 'bg-amber-200 text-amber-950'
            }`}>
              {serverStatus === 'ready'
                ? 'Online'
                : modelUnavailable
                  ? 'Model Unavailable'
                  : serverStatus === 'offline'
                    ? 'Offline'
                    : 'Checking'}
            </span>
          </div>

          <div className="space-y-3 font-mono text-xs">
            <div className="p-3 rounded-xl bg-white/20 border border-[#111111]/30 flex justify-between items-center hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div className="flex items-center gap-2">
                <Activity className="w-3.5 h-3.5 text-[#103B5C]" />
                <span className="text-slate-700">Backend Service:</span>
              </div>
              <span className="text-[#103B5C] font-bold">
                {serverStatus === 'offline' ? 'Unavailable (Offline)' : `FastAPI (${API_BASE_URL})`}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-white/20 border border-[#111111]/30 flex justify-between items-center hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div className="flex items-center gap-2">
                <Cpu className="w-3.5 h-3.5 text-[#103B5C]" />
                <span className="text-slate-700">Runtime Accelerator:</span>
              </div>
              <span className="text-[#103B5C] font-bold">
                {telemetry
                  ? telemetry.cuda_available
                    ? `${telemetry.gpu_name || 'CUDA'} (${telemetry.vram_allocated_mib ?? 0} / ${telemetry.vram_total_mib ?? 'N/A'} MiB)`
                    : `CPU (${readyData?.device || 'cpu'})`
                  : 'Unavailable'}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-white/20 border border-[#111111]/30 flex justify-between items-center hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div className="flex items-center gap-2">
                <Layers className="w-3.5 h-3.5 text-[#103B5C]" />
                <span className="text-slate-700">DL Framework:</span>
              </div>
              <span className="text-[#103B5C] font-bold">
                {telemetry
                  ? `MONAI ${telemetry.monai_version || 'Unavailable'} • PyTorch ${telemetry.pytorch_version || 'Unavailable'}`
                  : 'Not measured'}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-white/20 border border-[#111111]/30 flex justify-between items-center hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div className="flex items-center gap-2">
                <HardDrive className="w-3.5 h-3.5 text-[#103B5C]" />
                <span className="text-slate-700">Active Checkpoint:</span>
              </div>
              <span
                className={`font-bold truncate max-w-[190px] ${modelUnavailable ? 'text-red-800' : 'text-[#103B5C]'}`}
                title={modelUnavailable ? (readyData?.error || 'USB / Checkpoint unavailable') : `${VERIFIED_STAGE3_MODEL.checkpointFilename} (${VERIFIED_STAGE3_MODEL.version})`}
              >
                {modelUnavailable
                  ? 'Unavailable (Check Drive N:)'
                  : `${VERIFIED_STAGE3_MODEL.checkpointFilename} (${VERIFIED_STAGE3_MODEL.modelSizeMiB.toFixed(2)} MiB)`}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-white/20 border border-[#111111]/30 flex justify-between items-center hover:bg-[rgba(226,247,242,0.45)] transition-colors">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-3.5 h-3.5 text-[#103B5C]" />
                <span className="text-slate-700">System Memory &amp; Measured:</span>
              </div>
              <span className="text-[#103B5C] font-bold">
                {telemetry?.ram_total_gb != null
                  ? `${telemetry.ram_total_gb} GB RAM (${telemetry.ram_used_pct}% used)`
                  : 'Not measured'}
              </span>
            </div>
            {telemetry?.measured_at && (
              <div className="text-[10px] text-slate-600 text-right">
                Measured at: {new Date(telemetry.measured_at).toLocaleTimeString()}
              </div>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
