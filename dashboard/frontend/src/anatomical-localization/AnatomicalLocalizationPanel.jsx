import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MapPin,
  ChevronDown,
  Loader2,
  AlertTriangle,
  RefreshCw,
  Layers,
  ArrowRight,
} from 'lucide-react';
import AnatomicalOverlapChart from './AnatomicalOverlapChart';

const COMPARTMENT_TABS = [
  { id: 'wt', label: 'Whole Tumor', short: 'Whole Tumor' },
  { id: 'tc', label: 'Tumor Core', short: 'Tumor Core' },
  { id: 'et', label: 'Enhancing', short: 'Enhancing Tumor' },
];

const PANEL_TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'regions', label: 'Anatomical Regions' },
  { id: 'distribution', label: 'Distribution' },
];

export default function AnatomicalLocalizationPanel({
  patientId,
  localizationData,
  loading,
  error,
  onRunLocalization,
  activeCompartment,
  onCompartmentChange,
  showAnatomicalRegions,
  onToggleShowAnatomicalRegions,
  selectedRegionId,
  onSelectRegion,
  overlayOpacity,
  onChangeOverlayOpacity,
  defaultOpen = false,
  isOpen: controlledIsOpen,
  onToggleOpen,
}) {
  const [internalIsOpen, setInternalIsOpen] = useState(defaultOpen);
  const isOpen = controlledIsOpen !== undefined ? controlledIsOpen : internalIsOpen;
  const toggleOpen = () =>
    onToggleOpen ? onToggleOpen() : setInternalIsOpen((prev) => !prev);
  const [activePanelTab, setActivePanelTab] = useState('overview');

  const activeData = localizationData?.compartments?.[activeCompartment] || null;
  const regions = activeData?.regions || [];
  const majorThree = regions.filter((r) => r.region_id !== 0).slice(0, 3);
  const selectedRegion = regions.find((r) => r.region_id === selectedRegionId) || null;
  const activeCompMeta =
    COMPARTMENT_TABS.find((t) => t.id === activeCompartment) || COMPARTMENT_TABS[0];

  const hasValidResults = Boolean(
    localizationData?.reliable && localizationData?.has_tumor && activeData
  );

  return (
    <div
      className="rounded-xl border border-[#111111]/35 dark:border-white/20 bg-transparent shadow-xs select-none overflow-hidden transition-all duration-200 shrink-0"
      style={{ fontFamily: '"Times New Roman", Times, serif', order: isOpen ? 2 : 1 }}
    >
      {/* Unified Accordion Header matching Case & Volumetrics panels */}
      <div className="w-full flex items-center justify-between px-3.5 py-3 bg-[#E2F7F2]/80 hover:bg-[#D4F3EB] dark:bg-[#0E3547]/80 dark:hover:bg-[#124259] transition-colors border-b border-[#399DBA]/25 group">
        <button
          type="button"
          onClick={toggleOpen}
          aria-expanded={isOpen}
          className="flex-1 flex items-center gap-2 text-left min-w-0 cursor-pointer font-extrabold text-xs uppercase tracking-wider text-[#0A2540] dark:text-[#E2F7F2] font-mono focus:outline-none"
        >
          <span className="w-1.5 h-3.5 rounded-full bg-[#399DBA] shadow-[0_0_8px_rgba(57,157,186,0.5)] shrink-0" />
          <MapPin className="w-4 h-4 text-[#399DBA] group-hover:scale-110 transition-transform shrink-0" />
          <span className="truncate">Anatomical Localization</span>
          {localizationData?.reliable && (
            <span className="w-2 h-2 rounded-full bg-emerald-600 shrink-0" title="Localization ready" />
          )}
        </button>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            disabled={!patientId || loading}
            onClick={(e) => {
              e.stopPropagation();
              if (!isOpen) toggleOpen();
              onRunLocalization();
            }}
            title={localizationData ? 'Refresh anatomical localization' : 'Run anatomical localization'}
            aria-label={localizationData ? 'Refresh anatomical localization' : 'Run anatomical localization'}
            className="p-0.5 rounded-md bg-white/60 hover:bg-white border border-[#111111]/20 text-[#0A2540] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>

          <button
            type="button"
            onClick={toggleOpen}
            aria-label={isOpen ? 'Collapse Anatomical Localization' : 'Expand Anatomical Localization'}
            className="text-[#0A2540] dark:text-[#E2F7F2] cursor-pointer flex items-center"
          >
            <ChevronDown
              className={`w-4 h-4 transition-transform duration-200 ${
                isOpen ? 'rotate-180' : 'rotate-0'
              }`}
            />
          </button>
        </div>
      </div>

      <AnimatePresence initial={false}>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeInOut' }}
            className="overflow-hidden"
          >
            <div className="p-4 sm:p-5 space-y-4 text-[#111827]">
              {/* Initial Pre-Run State */}
              {!localizationData && !loading && !error && (
                <div className="py-3 text-center space-y-3">
                  <p className="text-xs text-slate-700 leading-relaxed">
                    Identify anatomical brain regions overlapping the active tumor segmentation using MNI152 registration.
                  </p>
                  <button
                    type="button"
                    disabled={!patientId}
                    onClick={onRunLocalization}
                    className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-[#103B5C] hover:bg-[#0c2c45] disabled:opacity-50 text-white text-xs font-semibold border border-[#111111] transition-colors cursor-pointer"
                  >
                    <MapPin className="w-3.5 h-3.5" />
                    <span>Identify Anatomical Regions</span>
                  </button>
                </div>
              )}

              {/* Loading State */}
              {loading && !localizationData && (
                <div className="py-5 flex flex-col items-center justify-center gap-2 text-xs text-[#103B5C]">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>Registering anatomical atlas to MRI...</span>
                </div>
              )}

              {/* Error / Unreliable Registration Notice */}
              {(error || (localizationData && !localizationData.reliable)) && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-400 text-amber-950 flex items-start gap-2.5 text-xs leading-relaxed">
                  <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
                  <span>
                    {error ||
                      localizationData?.error ||
                      'Anatomical localization could not be reliably determined for this MRI study.'}
                  </span>
                </div>
              )}

              {/* Empty Tumor Notice */}
              {localizationData?.reliable && localizationData?.has_tumor === false && (
                <div className="p-3 rounded-xl bg-white/70 border border-[#111111]/20 text-xs text-[#103B5C]">
                  Segmentation mask is empty for this case; no tumor overlap to localize.
                </div>
              )}

              {/* Main Tabbed Content */}
              {hasValidResults && (
                <>
                  {/* Tumor Compartment Segmented Control */}
                  <div className="grid grid-cols-3 gap-1 p-1 rounded-xl bg-white/70 border border-[#111111]/25">
                    {COMPARTMENT_TABS.map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => onCompartmentChange(tab.id)}
                        className={`py-1.5 px-2 rounded-lg text-[11px] font-semibold transition-all cursor-pointer ${
                          activeCompartment === tab.id
                            ? 'bg-[#103B5C] text-white shadow-2xs'
                            : 'text-[#103B5C] hover:bg-[#E2F7F2]'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {/* Internal 3-Tab Navigation */}
                  <div
                    role="tablist"
                    aria-label="Anatomical localization views"
                    className="flex items-center border-b border-[#111111]/20 gap-1"
                  >
                    {PANEL_TABS.map((tab) => {
                      const active = activePanelTab === tab.id;
                      return (
                        <button
                          key={tab.id}
                          type="button"
                          role="tab"
                          aria-selected={active}
                          onClick={() => setActivePanelTab(tab.id)}
                          className={`flex-1 py-2 px-1.5 text-[11.5px] text-center border-b-2 transition-all cursor-pointer ${
                            active
                              ? 'border-[#103B5C] text-[#103B5C] font-bold'
                              : 'border-transparent text-slate-600 hover:text-[#103B5C]'
                          }`}
                        >
                          {tab.label}
                        </button>
                      );
                    })}
                  </div>

                  {/* Active Tab Body */}
                  <AnimatePresence mode="wait" initial={false}>
                    <motion.div
                      key={activePanelTab}
                      initial={{ opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.16, ease: 'easeOut' }}
                    >
                      {activePanelTab === 'overview' && (
                        <div className="space-y-4">
                          {/* Primary Region & Hemisphere */}
                          <div className="space-y-1">
                            <span className="text-[11px] text-slate-600 block">
                              Primary Anatomical Region
                            </span>
                            <h3 className="text-base font-bold text-[#103B5C] leading-snug">
                              {activeData.primary_region || 'Unmapped'}
                            </h3>
                            <p className="text-xs text-slate-700">
                              {activeData.hemisphere_involvement}
                            </p>
                          </div>

                          {/* Compartment Volume & Registration Quality */}
                          <div className="flex items-baseline justify-between gap-3 py-3 border-y border-[#111111]/15">
                            <div>
                              <span className="text-[11px] text-slate-600 block">
                                {activeCompMeta.short} Volume
                              </span>
                              <span className="text-xl font-bold text-[#103B5C] tabular-nums">
                                {Number(activeData.total_volume_cm3 || 0).toFixed(2)} cm³
                              </span>
                            </div>
                            <div className="text-right">
                              <span className="text-[11px] text-slate-600 block">
                                Registration Alignment
                              </span>
                              <span className="text-xs font-semibold text-[#0F766E] tabular-nums">
                                {localizationData.registration?.quality_status} (Dice{' '}
                                {localizationData.registration?.brain_mask_dice})
                              </span>
                            </div>
                          </div>

                          {/* Top 3 Overlapping Regions with Minimal Progress Bars */}
                          {majorThree.length > 0 && (
                            <div className="space-y-2.5">
                              <span className="text-[11px] text-slate-600 block">
                                Major Overlapping Regions
                              </span>
                              <div className="space-y-2.5">
                                {majorThree.map((r) => (
                                  <div key={r.region_id} className="space-y-1">
                                    <div className="flex items-center justify-between gap-2 text-xs">
                                      <span className="flex items-center gap-2 text-[#103B5C] min-w-0">
                                        <span
                                          className="w-2 h-2 rounded-full shrink-0"
                                          style={{ backgroundColor: r.color }}
                                        />
                                        <span className="leading-snug break-words">
                                          {r.region_name}
                                        </span>
                                      </span>
                                      <span className="shrink-0 tabular-nums font-semibold text-[#103B5C]">
                                        {Number(r.overlap_cm3).toFixed(2)} cm³ ({Number(r.tumor_overlap_pct).toFixed(1)}%)
                                      </span>
                                    </div>
                                    <div className="w-full h-1.5 rounded-full bg-[#103B5C]/10 overflow-hidden">
                                      <div
                                        className="h-full rounded-full transition-all duration-300"
                                        style={{
                                          width: `${Math.max(2, Math.min(100, Number(r.tumor_overlap_pct) || 0))}%`,
                                          backgroundColor: r.color,
                                        }}
                                      />
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          <button
                            type="button"
                            onClick={() => setActivePanelTab('regions')}
                            className="w-full inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-white/75 hover:bg-[#E2F7F2] border border-[#111111]/25 text-xs font-semibold text-[#103B5C] transition-colors cursor-pointer"
                          >
                            <span>View All Anatomical Regions</span>
                            <ArrowRight className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      )}

                      {activePanelTab === 'regions' && (
                        <div className="rounded-xl border border-[#111111]/25 bg-white/70 overflow-hidden">
                          <table className="w-full text-left border-collapse text-[11.5px]">
                            <thead className="bg-[#E2F7F2] border-b border-[#111111]/20 text-[#103B5C]">
                              <tr>
                                <th className="py-2 px-2.5 font-bold">Region</th>
                                <th className="py-2 px-1.5 font-bold">Hemi</th>
                                <th className="py-2 px-1.5 font-bold text-right">cm³</th>
                                <th className="py-2 px-2.5 font-bold text-right">Overlap</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-[#111111]/10">
                              {regions.map((r) => {
                                const isSelected = selectedRegionId === r.region_id;
                                const selectable = r.region_id !== 0;
                                return (
                                  <tr
                                    key={r.region_id}
                                    onClick={() =>
                                      selectable &&
                                      onSelectRegion(isSelected ? null : r.region_id)
                                    }
                                    className={`transition-colors ${
                                      isSelected
                                        ? 'bg-[#CDEEE7] font-semibold'
                                        : selectable
                                        ? 'hover:bg-[#E2F7F2]/70 cursor-pointer'
                                        : 'bg-slate-50/80 text-slate-600'
                                    }`}
                                    title={
                                      r.structure_overlap_pct !== null &&
                                      r.structure_overlap_pct !== undefined
                                        ? `${r.overlap_mm3} mm³ · ${r.structure_overlap_pct}% of structure`
                                        : `${r.overlap_mm3} mm³`
                                    }
                                  >
                                    <td className="py-2.5 px-2.5 text-[#103B5C] align-top">
                                      <div className="flex items-start gap-2">
                                        <span
                                          className="w-2.5 h-2.5 rounded-full shrink-0 mt-1 border border-[#111111]/25"
                                          style={{ backgroundColor: r.color }}
                                        />
                                        <span className="whitespace-normal break-words leading-snug">
                                          {r.region_name}
                                        </span>
                                      </div>
                                    </td>
                                    <td className="py-2.5 px-1.5 text-slate-700 align-top whitespace-nowrap">
                                      {r.hemisphere}
                                    </td>
                                    <td className="py-2.5 px-1.5 text-right tabular-nums text-[#103B5C] align-top whitespace-nowrap">
                                      {Number(r.overlap_cm3).toFixed(2)}
                                    </td>
                                    <td className="py-2.5 px-2.5 text-right tabular-nums font-semibold text-[#103B5C] align-top whitespace-nowrap">
                                      {Number(r.tumor_overlap_pct).toFixed(1)}%
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                      )}

                      {activePanelTab === 'distribution' && (
                        <AnatomicalOverlapChart
                          regions={regions}
                          totalVolumeCm3={activeData.total_volume_cm3}
                          compartmentLabel={activeCompMeta.label}
                          selectedRegionId={selectedRegionId}
                          onSelectRegion={onSelectRegion}
                        />
                      )}
                    </motion.div>
                  </AnimatePresence>

                  {/* Compact Anatomical Overlay Control (Persistent Across All 3 Tabs) */}
                  <div className="pt-3 border-t border-[#111111]/15 space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 text-xs font-semibold text-[#103B5C]">
                        <Layers className="w-3.5 h-3.5 text-[#0F766E]" />
                        <span>Anatomical Overlay</span>
                      </span>

                      <button
                        type="button"
                        role="switch"
                        aria-checked={showAnatomicalRegions}
                        onClick={onToggleShowAnatomicalRegions}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold border border-[#111111] transition-colors cursor-pointer ${
                          showAnatomicalRegions
                            ? 'bg-[#0F766E] text-white'
                            : 'bg-white text-[#103B5C] hover:bg-[#E2F7F2]'
                        }`}
                      >
                        <span
                          className={`w-2 h-2 rounded-full ${
                            showAnatomicalRegions ? 'bg-emerald-200' : 'bg-slate-400'
                          }`}
                        />
                        <span>{showAnatomicalRegions ? 'ON' : 'OFF'}</span>
                      </button>
                    </div>

                    {showAnatomicalRegions && (
                      <div className="space-y-2">
                        <div className="flex items-center justify-between text-[11px] text-slate-700">
                          <span>Overlay Opacity</span>
                          <span className="font-semibold text-[#103B5C] tabular-nums">
                            {Math.round(overlayOpacity * 100)}%
                          </span>
                        </div>
                        <input
                          type="range"
                          min="0.1"
                          max="0.9"
                          step="0.05"
                          value={overlayOpacity}
                          onChange={(e) => onChangeOverlayOpacity(parseFloat(e.target.value))}
                          className="w-full accent-[#0F766E] cursor-pointer"
                        />
                        {selectedRegion && (
                          <div className="flex items-center gap-2 text-[11px] text-[#103B5C] bg-[#E2F7F2] border border-[#111111]/20 rounded-lg px-2.5 py-1.5">
                            <span
                              className="w-2 h-2 rounded-full shrink-0"
                              style={{ backgroundColor: selectedRegion.color }}
                            />
                            <span className="leading-snug">
                              Highlighted: <strong>{selectedRegion.region_name}</strong> ·{' '}
                              {Number(selectedRegion.overlap_cm3).toFixed(2)} cm³ (
                              {Number(selectedRegion.tumor_overlap_pct).toFixed(1)}%)
                            </span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Subtle Atlas & Research-Use Footer */}
                  <div className="pt-3 border-t border-[#111111]/15 space-y-1 text-[10.5px] text-slate-600 leading-relaxed">
                    <div>
                      <span className="font-semibold text-[#103B5C]">
                        {localizationData.atlas?.atlas_version}
                      </span>{' '}
                      · {localizationData.atlas?.coordinate_system}
                    </div>
                    <p className="italic">{localizationData.disclaimer}</p>
                  </div>
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
