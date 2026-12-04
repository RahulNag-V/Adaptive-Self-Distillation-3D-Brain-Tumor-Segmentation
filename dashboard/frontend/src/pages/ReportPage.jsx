import React, { useState, useEffect, useRef } from 'react';
import {
  Printer,
  Download,
  FileText,
  Eye,
  X,
} from 'lucide-react';
import { client } from '../api/client';
import { getPatientTumorBurden, getSliceUrl } from '../api/segmentation';
import { fetchModelComparison } from '../api/benchmarks';
import { VERIFIED_STAGE3_MODEL, VERIFIED_STAGE3_PROGRESSION, formatHd95Value } from '../utils/verifiedModelStats';
import ReportExportController from '../clinical-report-export/ReportExportController';
import { fetchAnatomicalLocalization } from '../anatomical-localization/localizationService';

export default function ReportPage({ currentResult, onNavigate }) {
  const [patients, setPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState(
    currentResult?.session_id || ''
  );
  const [burdenData, setBurdenData] = useState(null);
  const [burdenError, setBurdenError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedModality, setSelectedModality] = useState('flair');
  const [showPreviewModal, setShowPreviewModal] = useState(false);
  const [verifiedStats, setVerifiedStats] = useState(null);
  const [authorizedPrintData, setAuthorizedPrintData] = useState(null);
  const [localizationData, setLocalizationData] = useState(null);
  const [sliceErrors, setSliceErrors] = useState({ axial: false, coronal: false, sagittal: false });
  const exportControllerRef = useRef(null);

  // Sync with the currently active patient or research case (never fall back to a default validation patient)
  useEffect(() => {
    setSelectedPatientId(currentResult?.session_id || '');
    setAuthorizedPrintData(null);
    setBurdenData(null);
    setBurdenError(null);
  }, [currentResult?.session_id]);

  // Load patients metadata + verified Stage 3 cohort stats
  useEffect(() => {
    async function loadInitial() {
      try {
        const [patRes, compRes] = await Promise.all([
          client.get('/api/patients').catch(() => null),
          fetchModelComparison().catch(() => null),
        ]);
        const list = patRes?.data?.patients || [];
        if (list.length > 0) {
          setPatients(list);
        }
        if (compRes?.active_model_verified_stats) {
          setVerifiedStats(compRes.active_model_verified_stats);
        }
      } catch (err) {
        console.warn('Failed to fetch initial report metadata:', err);
      }
    }
    loadInitial();
  }, []);

  const selectedPatientMeta = patients.find((p) => p.id === selectedPatientId);
  const isLiveSession = Boolean(currentResult?.session_id && currentResult.session_id === selectedPatientId);
  const segSource = isLiveSession
    ? 'prediction'
    : selectedPatientMeta?.has_prediction
      ? 'prediction'
      : 'ground_truth';

  // Fetch tumor burden for selected patient
  useEffect(() => {
    async function loadBurden() {
      setLoading(true);
      setBurdenError(null);
      setBurdenData(null);
      try {
        const data = await getPatientTumorBurden(selectedPatientId, segSource);
        if (data?.success) {
          setBurdenData(data);
        } else {
          setBurdenError('Volumetric burden payload unavailable for this subject.');
        }
      } catch (err) {
        console.error('Failed to load tumor burden for report:', err);
        setBurdenError(err.message || 'Unable to compute volumetric burden from backend.');
      } finally {
        setLoading(false);
      }
    }
    if (selectedPatientId) {
      loadBurden();
    } else {
      setLoading(false);
    }
  }, [selectedPatientId, segSource]);

  // Load optional anatomical localization when active patient/source changes (non-blocking)
  useEffect(() => {
    if (!selectedPatientId) {
      setLocalizationData(null);
      return undefined;
    }
    const controller = new AbortController();
    fetchAnatomicalLocalization(selectedPatientId, {
      segSource,
      signal: controller.signal,
    })
      .then((res) => {
        if (!controller.signal.aborted && res?.success && res?.reliable && res?.has_tumor) {
          setLocalizationData(res);
        } else if (!controller.signal.aborted) {
          setLocalizationData(null);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setLocalizationData(null);
      });
    return () => controller.abort();
  }, [selectedPatientId, segSource]);

  // Clear temporary authorized print patient details after printing finishes
  useEffect(() => {
    const handleAfterPrint = () => {
      setAuthorizedPrintData(null);
    };
    window.addEventListener('afterprint', handleAfterPrint);
    return () => window.removeEventListener('afterprint', handleAfterPrint);
  }, []);

  const handlePrint = () => {
    exportControllerRef.current?.startPrint();
  };

  const handleDownloadPdf = () => {
    exportControllerRef.current?.startDownloadPdf();
  };

  useEffect(() => {
    setSliceErrors({ axial: false, coronal: false, sagittal: false });
  }, [selectedPatientId, selectedModality, segSource]);

  const dims = burdenData?.dimensions || burdenData?.volume_dimensions || null;
  const peakAxialSlice =
    burdenData?.whole_tumor?.maximum_cross_sectional_area?.peak_axial_slice_index ??
    (dims ? Math.floor((dims[2] || 0) / 2) : null);
  const coronalSlice = dims ? Math.floor((dims[1] || 0) / 2) : null;
  const sagittalSlice = dims ? Math.floor((dims[0] || 0) / 2) : null;
  const canExportReport = Boolean(selectedPatientId && burdenData?.success && !loading && !burdenError);

  const fmtVol = (v) => (v !== null && v !== undefined && !Number.isNaN(Number(v)) ? `${Number(v).toFixed(3)} cm³` : (loading ? 'Loading...' : 'Unavailable'));
  const fmtInt = (v) => (v !== null && v !== undefined && !Number.isNaN(Number(v)) ? Number(v).toLocaleString() : (loading ? '...' : 'N/A'));
  const fmtShare = (part, total) => {
    if (part == null || total == null || Number(total) <= 0) return loading ? '...' : 'N/A';
    return `${((Number(part) / Number(total)) * 100).toFixed(1)}% (of WT)`;
  };
  const icbPct = burdenData?.relative_tumor_burden?.relative_burden_percentage;
  const fmtIcb = icbPct != null ? `${Number(icbPct).toFixed(2)}%` : (loading ? '...' : 'N/A');

  const cohortMeanDice = verifiedStats?.validation_metrics?.mean_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.meanDice;
  const cohortWtDice = verifiedStats?.validation_metrics?.WT_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.wtDice;
  const cohortTcDice = verifiedStats?.validation_metrics?.TC_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.tcDice;
  const cohortEtDice = verifiedStats?.validation_metrics?.ET_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.etDice;
  const cohortHd95 = verifiedStats?.validation_metrics?.mean_hd95_finite_only_voxels ?? VERIFIED_STAGE3_PROGRESSION.stage3.meanHd95FiniteVoxels;
  const activeCheckpointName = verifiedStats?.checkpoint_filename || VERIFIED_STAGE3_MODEL.checkpointFilename;
  const activeVersion = verifiedStats?.version || VERIFIED_STAGE3_MODEL.version;

  const liveCaseMetrics = isLiveSession && currentResult?.ground_truth_available ? currentResult.metrics : null;
  const liveCaseHd95 = liveCaseMetrics ? formatHd95Value(liveCaseMetrics.mean_hd95 ?? liveCaseMetrics.mean_hd95_finite_only, 'voxels', 2) : null;

  const axialImgUrl =
    selectedPatientId && burdenData?.success && peakAxialSlice !== null
      ? getSliceUrl({ patientId: selectedPatientId, plane: 'axial', index: peakAxialSlice, modality: selectedModality, segSource, opacity: 0.75, showOverlay: true })
      : '';
  const coronalImgUrl =
    selectedPatientId && burdenData?.success && coronalSlice !== null
      ? getSliceUrl({ patientId: selectedPatientId, plane: 'coronal', index: coronalSlice, modality: selectedModality, segSource, opacity: 0.75, showOverlay: true })
      : '';
  const sagittalImgUrl =
    selectedPatientId && burdenData?.success && sagittalSlice !== null
      ? getSliceUrl({ patientId: selectedPatientId, plane: 'sagittal', index: sagittalSlice, modality: selectedModality, segSource, opacity: 0.75, showOverlay: true })
      : '';

  const renderSliceBox = (planeKey, imgUrl, altLabel) => {
    if (!imgUrl || sliceErrors[planeKey]) {
      return (
        <div className="aspect-square bg-slate-100 flex flex-col items-center justify-center p-4 text-center text-xs font-mono text-slate-600">
          <span>MRI slice image unavailable</span>
        </div>
      );
    }
    return (
      <div className="aspect-square bg-black flex items-center justify-center relative">
        <img
          src={imgUrl}
          alt={altLabel}
          className="w-full h-full object-contain"
          onError={() => setSliceErrors((prev) => ({ ...prev, [planeKey]: true }))}
        />
      </div>
    );
  };

  return (
    <div className="max-w-5xl mx-auto p-4 sm:p-6 lg:p-8 print:p-0 print:m-0 print:max-w-none print:w-full space-y-6 print:space-y-4 text-[#111827]">
      {/* 1. REPORT CONTROL TOOLBAR (Hidden in Print Mode) */}
      <div className="print:hidden card-transparent rounded-2xl p-4 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <div className="p-2.5 rounded-xl bg-white/20 border border-[#111111]/30 text-[#103B5C] shrink-0">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold text-[#103B5C] tracking-tight">
              Academic &amp; Clinical Research Report Generator
            </h1>
            <p className="text-xs text-slate-700">
              Export verified Stage 3 quantitative volumetric findings and validation benchmarks to PDF.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 w-full sm:w-auto justify-end flex-wrap">
          {/* Open In 3D Viewer */}
          <button
            onClick={() => onNavigate && onNavigate('viewer')}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/20 hover:bg-[rgba(226,247,242,0.65)] border border-[#111111] text-[#103B5C] text-xs font-mono font-bold transition-all cursor-pointer shadow-xs"
          >
            <Eye className="w-3.5 h-3.5 text-[#103B5C]" />
            <span className="hidden sm:inline">3D Viewer</span>
          </button>

          {/* Centered In-App Preview Button */}
          <button
            type="button"
            disabled={!canExportReport}
            onClick={() => setShowPreviewModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/20 hover:bg-[rgba(226,247,242,0.65)] border border-[#111111] text-[#103B5C] text-xs font-mono font-bold transition-all cursor-pointer shadow-xs disabled:opacity-50 disabled:cursor-not-allowed"
            title={canExportReport ? 'Preview report centered in application' : 'Load an active MRI case to preview report'}
          >
            <Eye className="w-3.5 h-3.5 text-[#103B5C]" />
            <span className="hidden sm:inline">Preview in Center</span>
          </button>

          {/* Protected Download PDF & Print Buttons */}
          <button
            type="button"
            disabled={!canExportReport}
            onClick={handleDownloadPdf}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#0F766E] hover:bg-[#0d645d] border border-[#111111] text-white text-xs font-bold shadow-[0_4px_12px_rgba(0,0,0,0.10)] transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Download className="w-4 h-4" />
            <span>Download PDF</span>
          </button>

          <button
            type="button"
            disabled={!canExportReport}
            onClick={handlePrint}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#103B5C] hover:bg-[#0c2c45] border border-[#111111] text-white text-xs font-bold shadow-[0_4px_12px_rgba(0,0,0,0.10)] transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Printer className="w-4 h-4" />
            <span>Print Report</span>
          </button>
        </div>
      </div>

      {/* EMPTY STATE WHEN NO ACTIVE PATIENT SESSION IS LOADED */}
      {!selectedPatientId ? (
        <div className="card-transparent rounded-2xl p-8 sm:p-12 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-white/30 border border-[#111111]/30 flex items-center justify-center mx-auto text-[#103B5C]">
            <FileText className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-[#103B5C]">
            No Active MRI Patient Session Selected
          </h2>
          <p className="text-xs sm:text-sm text-slate-700 max-w-xl mx-auto leading-relaxed">
            Clinical reports require an active authenticated MRI segmentation session or selected BraTS cohort subject.
            No patient-specific volumes or slice previews are displayed until a valid case is loaded.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => onNavigate && onNavigate('upload')}
              className="px-4 py-2 rounded-xl bg-[#103B5C] hover:bg-[#0c2c45] border border-[#111111] text-white text-xs font-bold cursor-pointer"
            >
              Upload MRI Scan
            </button>
            <button
              type="button"
              onClick={() => onNavigate && onNavigate('viewer')}
              className="px-4 py-2 rounded-xl bg-white/30 hover:bg-[rgba(226,247,242,0.65)] border border-[#111111] text-[#103B5C] text-xs font-bold cursor-pointer"
            >
              Open 3D Workspace
            </button>
          </div>
        </div>
      ) : (
      /* 2. PRINTABLE ACADEMIC & CLINICAL REPORT DOCUMENT */
      <div className="bg-white text-[#111827] border border-[#111111] print:bg-white print:text-black print:border-none rounded-2xl print:rounded-none p-6 sm:p-10 print:p-0 space-y-8 print:space-y-4 shadow-[0_4px_12px_rgba(0,0,0,0.10)] print:shadow-none font-sans print:flex print:flex-col print:min-h-[268mm]">

        {/* AUTHORIZED INSTITUTIONAL & PERSONALIZED HEADER (Shown when authorized for export/print) */}
        {authorizedPrintData && (
          <div className="border-b-2 border-[#103B5C] pb-4 space-y-3">
            <div className="text-center space-y-0.5">
              <div className="text-lg font-bold text-[#103B5C] print:text-black">
                {authorizedPrintData.prepared_by?.institution_name}
              </div>
              <div className="text-xs text-slate-600 print:text-zinc-700">
                {authorizedPrintData.prepared_by?.institution_location}
              </div>
              <div className="text-base font-bold text-black pt-2">
                Clinical MRI Analysis Report
              </div>
              <div className="text-xs italic text-[#0F766E] print:text-zinc-700">
                Powered by Neuro Resonence AI
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-300 space-y-0.5">
                <div className="font-bold text-[#103B5C] uppercase text-[10px]">Patient Information</div>
                <div><strong>Name:</strong> {authorizedPrintData.patient_details?.patient_name}</div>
                <div><strong>Age:</strong> {authorizedPrintData.patient_details?.patient_age} years</div>
                <div><strong>Gender:</strong> {authorizedPrintData.patient_details?.patient_gender}</div>
                <div><strong>Report Date &amp; Time:</strong> {authorizedPrintData.generated_at}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-300 space-y-0.5">
                <div className="font-bold text-[#103B5C] uppercase text-[10px]">Prepared By (Self-Reported)</div>
                <div><strong>Full Name:</strong> {authorizedPrintData.prepared_by?.full_name}</div>
                <div><strong>Designation:</strong> {authorizedPrintData.prepared_by?.designation}</div>
                <div><strong>Specialization:</strong> {authorizedPrintData.prepared_by?.specialization}</div>
                {authorizedPrintData.prepared_by?.department && (
                  <div><strong>Department:</strong> {authorizedPrintData.prepared_by.department}</div>
                )}
                {authorizedPrintData.prepared_by?.qualifications && (
                  <div><strong>Qualifications:</strong> {authorizedPrintData.prepared_by.qualifications} (Self-Reported)</div>
                )}
                {authorizedPrintData.prepared_by?.medical_registration_number && (
                  <div><strong>Reg. No. (Self-Reported):</strong> {authorizedPrintData.prepared_by.medical_registration_number}</div>
                )}
                <div><strong>Hospital / Institution:</strong> {authorizedPrintData.prepared_by?.institution_name}</div>
              </div>
            </div>
          </div>
        )}

        {/* DOCUMENT HEADER */}
        <div className="border-b border-[#111111]/20 print:border-zinc-300 pb-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <img
              src="/nrai-logo.png"
              alt="Neuro Resonence AI Logo"
              className="w-12 h-12 object-contain shrink-0 filter drop-shadow-sm print:filter-none"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-lg text-[#103B5C] print:text-black tracking-tight">
                  Neuro Resonence AI
                </span>
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-slate-100 text-[#103B5C] border border-[#111111]/30 print:bg-zinc-200 print:text-zinc-800 print:border-none font-bold">
                  Research Workstation
                </span>
              </div>
              <p className="text-xs text-slate-600 print:text-zinc-600">
                Department of Radiological AI &amp; Neuro-Oncology Computing
              </p>
            </div>
          </div>

          <div className="text-left sm:text-right font-mono text-xs text-[#64748B] print:text-zinc-600 space-y-0.5 font-bold">
            <div>Document: <strong className="text-[#103B5C] print:text-black">NRAI-QUANT-REPORT</strong></div>
            <div>Generated: {new Date().toLocaleDateString()} {new Date().toLocaleTimeString()}</div>
            <div>Model: {activeCheckpointName} ({activeVersion})</div>
          </div>
        </div>

        {/* PATIENT & SCAN METADATA SECTION */}
        <section className="grid grid-cols-2 sm:grid-cols-4 gap-4 p-4 rounded-xl bg-[#F8FCFB] print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-200 text-xs font-mono">
          <div className="space-y-0.5">
            <span className="text-[10px] text-[#64748B] print:text-zinc-500 uppercase font-bold block">Subject / Case ID</span>
            <div className="font-bold text-[#103B5C] print:text-black text-sm truncate">{selectedPatientId || 'Unavailable'}</div>
          </div>

          <div className="space-y-0.5">
            <span className="text-[10px] text-[#64748B] print:text-zinc-500 uppercase font-bold block">Voxel Dimensions</span>
            <div className="font-bold text-[#111827] print:text-black">
              {dims ? `${dims[0]} × ${dims[1]} × ${dims[2]}` : (loading ? 'Loading...' : 'Unavailable')}
            </div>
          </div>

          <div className="space-y-0.5">
            <span className="text-[10px] text-[#64748B] print:text-zinc-500 uppercase font-bold block">Spatial Resolution</span>
            <div className="font-bold text-[#103B5C] print:text-teal-700">1.0 &times; 1.0 &times; 1.0 mm&sup3; Iso</div>
          </div>

          <div className="space-y-0.5">
            <span className="text-[10px] text-[#64748B] print:text-zinc-500 uppercase font-bold block">Assessment Source</span>
            <div className="font-bold text-[#103B5C] print:text-sky-700 truncate">
              {burdenData?.assessment_source_label || (segSource === 'prediction' ? 'AI Prediction Mask' : 'Ground Truth Annotation')}
            </div>
          </div>
        </section>

        {/* QUANTITATIVE VOLUMETRICS TABLE */}
        <section className="space-y-3 print:space-y-2 print:break-inside-avoid">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-[#103B5C] print:text-zinc-800">
              1. Lesion Volumetric Compartment Quantitation
            </h2>
            <span className="text-[11px] font-mono text-[#64748B] print:text-zinc-500 font-bold">
              {burdenError ? burdenError : '1.0 mm³ voxel = 0.001 cm³'}
            </span>
          </div>

          <div className="overflow-x-auto rounded-xl border border-[#98D9CE]/60 print:border-zinc-300">
            <table className="w-full text-left text-xs font-mono border-collapse">
              <thead>
                <tr className="bg-[#F8FCFB] print:bg-zinc-200 text-[#64748B] print:text-zinc-700 border-b border-[#98D9CE]/60 print:border-zinc-300">
                  <th className="py-2.5 px-4 font-bold">Anatomical Region</th>
                  <th className="py-2.5 px-4 font-bold">Volume (cm&sup3;)</th>
                  <th className="py-2.5 px-4 font-bold">Voxel Count</th>
                  <th className="py-2.5 px-4 font-bold">Intracranial Burden</th>
                  <th className="py-2.5 px-4 font-bold">Clinical Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#98D9CE]/40 print:divide-zinc-200">
                <tr className="hover:bg-[#F8FCFB]/50 print:hover:bg-transparent">
                  <td className="py-3 px-4 font-bold text-[#103B5C] print:text-black flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#EAB308] inline-block shrink-0" />
                    <span>Whole Tumor (WT)</span>
                  </td>
                  <td className="py-3 px-4 font-bold text-[#B45309] print:text-amber-700 text-sm">
                    {fmtVol(burdenData?.whole_tumor?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] font-bold print:text-black">
                    {fmtInt(burdenData?.whole_tumor?.voxel_count)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] print:text-black font-bold">
                    {fmtIcb}
                  </td>
                  <td className="py-3 px-4 text-[#475569] print:text-zinc-600 font-sans text-[11px]">
                    Combined edema, active core, and necrotic regions (Labels 1, 2, 3)
                  </td>
                </tr>

                <tr className="hover:bg-[#F8FCFB]/50 print:hover:bg-transparent">
                  <td className="py-3 px-4 font-bold text-[#103B5C] print:text-black flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#F43F5E] inline-block shrink-0" />
                    <span>Tumor Core (TC)</span>
                  </td>
                  <td className="py-3 px-4 font-bold text-[#DC2626] print:text-rose-700 text-sm">
                    {fmtVol(burdenData?.tumor_core?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] font-bold print:text-black">
                    {fmtInt(burdenData?.tumor_core?.voxel_count)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] print:text-black font-bold">
                    {fmtShare(burdenData?.tumor_core?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#475569] print:text-zinc-600 font-sans text-[11px]">
                    Necrotic / non-enhancing core + active enhancing tissue (Labels 1, 3)
                  </td>
                </tr>

                <tr className="hover:bg-[#F8FCFB]/50 print:hover:bg-transparent">
                  <td className="py-3 px-4 font-bold text-[#103B5C] print:text-black flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#06B6D4] inline-block shrink-0" />
                    <span>Enhancing Tumor (ET)</span>
                  </td>
                  <td className="py-3 px-4 font-bold text-[#0891B2] print:text-cyan-700 text-sm">
                    {fmtVol(burdenData?.enhancing_tumor?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] font-bold print:text-black">
                    {fmtInt(burdenData?.enhancing_tumor?.voxel_count)}
                  </td>
                  <td className="py-3 px-4 text-[#111827] print:text-black font-bold">
                    {fmtShare(burdenData?.enhancing_tumor?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#475569] print:text-zinc-600 font-sans text-[11px]">
                    Active gadolinium-enhancing hyperintense angiogenic rim (Label 3)
                  </td>
                </tr>

                <tr className="hover:bg-[#F8FCFB]/50 print:hover:bg-transparent">
                  <td className="py-3 px-4 font-bold text-[#475569] print:text-zinc-800 flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#16A6A0] inline-block shrink-0" />
                    <span>Peritumoral Edema (ED)</span>
                  </td>
                  <td className="py-3 px-4 font-bold text-[#103B5C] print:text-black">
                    {fmtVol(burdenData?.subcomponents?.edema?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#64748B] font-bold print:text-zinc-600">
                    {fmtInt(burdenData?.subcomponents?.edema?.voxel_count)}
                  </td>
                  <td className="py-3 px-4 text-[#64748B] font-bold print:text-zinc-600">
                    {fmtShare(burdenData?.subcomponents?.edema?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}
                  </td>
                  <td className="py-3 px-4 text-[#475569] print:text-zinc-600 font-sans text-[11px]">
                    Vasogenic edema infiltrating adjacent brain parenchyma (Label 2)
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        {/* MULTIPLANAR SLICE SNAPSHOTS */}
        <section className="space-y-3 print:space-y-2 print:break-inside-avoid">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-[#103B5C] print:text-zinc-800">
              2. Synchronized Multiplanar Slice Snapshots
            </h2>
            <span className="text-[11px] font-mono text-[#64748B] print:text-zinc-500 font-bold">
              Axial, Coronal &amp; Sagittal Overlay ({selectedModality.toUpperCase()} • {segSource === 'prediction' ? 'AI Mask' : 'Ground Truth'})
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-xl bg-white print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-300 overflow-hidden flex flex-col shadow-xs">
              <div className="p-2.5 border-b border-[#98D9CE]/60 print:border-zinc-300 flex items-center justify-between text-xs font-mono bg-[#F8FCFB]">
                <span className="font-bold text-[#103B5C] print:text-black">Axial (Z: {peakAxialSlice})</span>
                <span className="text-[#103B5C] print:text-teal-700 text-[10px] font-bold">Peak Tumor Area</span>
              </div>
              {renderSliceBox('axial', axialImgUrl, 'Axial Snapshot')}
            </div>

            <div className="rounded-xl bg-white print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-300 overflow-hidden flex flex-col shadow-xs">
              <div className="p-2.5 border-b border-[#98D9CE]/60 print:border-zinc-300 flex items-center justify-between text-xs font-mono bg-[#F8FCFB]">
                <span className="font-bold text-[#103B5C] print:text-black">Coronal (Y: {coronalSlice ?? 'N/A'})</span>
                <span className="text-[#64748B] print:text-zinc-500 text-[10px] font-bold">Center Ventricles</span>
              </div>
              {renderSliceBox('coronal', coronalImgUrl, 'Coronal Snapshot')}
            </div>

            <div className="rounded-xl bg-white print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-300 overflow-hidden flex flex-col shadow-xs">
              <div className="p-2.5 border-b border-[#98D9CE]/60 print:border-zinc-300 flex items-center justify-between text-xs font-mono bg-[#F8FCFB]">
                <span className="font-bold text-[#103B5C] print:text-black">Sagittal (X: {sagittalSlice ?? 'N/A'})</span>
                <span className="text-[#64748B] print:text-zinc-500 text-[10px] font-bold">Mid-Hemisphere</span>
              </div>
              {renderSliceBox('sagittal', sagittalImgUrl, 'Sagittal Snapshot')}
            </div>
          </div>
        </section>

        {/* ALGORITHMIC PROVENANCE & VALIDATION */}
        <section className="space-y-3 print:space-y-2 print:break-inside-avoid">
          <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-[#103B5C] print:text-zinc-800">
            3. Algorithmic Provenance &amp; Verified Stage 3 Benchmark
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
            <div className="p-4 rounded-xl bg-[#F8FCFB] print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-200 space-y-2">
              <span className="font-bold text-[#103B5C] print:text-black block">Inference Engine Specifications</span>
              <div className="space-y-1 text-[#475569] print:text-zinc-600 text-[11px]">
                <div>Architecture: <strong className="text-[#103B5C] print:text-black font-bold">UNETR 3D ({VERIFIED_STAGE3_MODEL.stateElementsFormatted})</strong></div>
                <div>Methodology: <strong className="text-[#103B5C] print:text-black font-bold">Adaptive Self-Distillation ({activeVersion})</strong></div>
                <div>Checkpoint: <strong className="text-[#103B5C] print:text-black font-bold">{activeCheckpointName} ({VERIFIED_STAGE3_MODEL.modelSizeMiB.toFixed(2)} MiB)</strong></div>
                <div>Sliding Window: <strong className="text-[#103B5C] print:text-black font-bold">96 &times; 96 &times; 96 (4 ch, overlap 0.25)</strong></div>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#F8FCFB] print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-200 space-y-2">
              <span className="font-bold text-[#103B5C] print:text-black block">
                {liveCaseMetrics ? 'Live Case Metrics (vs GT) & Cohort Benchmark' : 'Stage 3 Holdout Validation (100 Patients)'}
              </span>
              <div className="grid grid-cols-3 gap-2 text-center pt-1">
                <div className="p-2.5 rounded bg-white print:bg-white border border-[#98D9CE]/60 print:border-zinc-300">
                  <span className="text-[10px] text-[#64748B] print:text-zinc-500 block font-bold">
                    {liveCaseMetrics ? 'Case Mean Dice' : 'Mean Dice'}
                  </span>
                  <span className="font-bold text-[#103B5C] print:text-teal-700">
                    {((liveCaseMetrics?.mean_dice ?? cohortMeanDice) * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="p-2.5 rounded bg-white print:bg-white border border-[#98D9CE]/60 print:border-zinc-300">
                  <span className="text-[10px] text-[#64748B] print:text-zinc-500 block font-bold">
                    {liveCaseMetrics ? 'WT / TC / ET' : 'ET Dice'}
                  </span>
                  <span className="font-bold text-[#103B5C] print:text-sky-700">
                    {liveCaseMetrics
                      ? `${((liveCaseMetrics.WT_dice ?? 0) * 100).toFixed(0)}/${((liveCaseMetrics.TC_dice ?? 0) * 100).toFixed(0)}/${((liveCaseMetrics.ET_dice ?? 0) * 100).toFixed(0)}%`
                      : `${(cohortEtDice * 100).toFixed(1)}%`}
                  </span>
                </div>
                <div className="p-2.5 rounded bg-white print:bg-white border border-[#98D9CE]/60 print:border-zinc-300">
                  <span className="text-[10px] text-[#64748B] print:text-zinc-500 block font-bold">Finite HD95</span>
                  <span className="font-bold text-[#103B5C] print:text-black">
                    {liveCaseMetrics
                      ? (liveCaseHd95?.hasValue ? `${liveCaseHd95.text} vox` : 'Undefined')
                      : `${cohortHd95.toFixed(2)} vox`}
                  </span>
                </div>
              </div>
              {liveCaseMetrics && (
                <div className="text-[10px] text-[#475569]">
                  Stage 3 Cohort (n=100): Mean {(cohortMeanDice * 100).toFixed(2)}% • WT {(cohortWtDice * 100).toFixed(1)}% • TC {(cohortTcDice * 100).toFixed(1)}% • ET {(cohortEtDice * 100).toFixed(1)}% • HD95 {cohortHd95.toFixed(2)} vox
                </div>
              )}
            </div>
          </div>
        </section>

        {/* OPTIONAL: TUMOR ANATOMICAL LOCALIZATION ANALYSIS */}
        {localizationData?.success && localizationData?.reliable && localizationData?.has_tumor && (() => {
          const wtLoc = localizationData.compartments?.wt;
          if (!wtLoc) return null;
          const topRegions = (wtLoc.regions || []).slice(0, 8);
          return (
            <section className="space-y-3 pt-2 print:space-y-2 print:break-inside-avoid">
              <div className="flex items-center justify-between border-b border-[#98D9CE]/60 print:border-zinc-300 pb-1.5">
                <h3 className="text-xs font-mono font-bold uppercase text-[#103B5C] print:text-black">
                  Tumor Anatomical Localization Analysis
                </h3>
                <span className="text-[10px] font-mono text-[#64748B] print:text-zinc-600">
                  {localizationData.atlas?.atlas_version} · Quality: {localizationData.registration?.quality_status} (Dice {localizationData.registration?.brain_mask_dice})
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
                <div className="p-3 rounded-lg bg-[#F8FCFB] print:bg-zinc-50 border border-[#98D9CE]/60 print:border-zinc-300">
                  <span className="text-[10px] text-[#64748B] uppercase block">Primary Anatomical Region (WT)</span>
                  <strong className="text-[#103B5C] print:text-black">{wtLoc.primary_region || 'Unmapped'}</strong>
                </div>
                <div className="p-3 rounded-lg bg-[#F8FCFB] print:bg-zinc-50 border border-[#98D9CE]/60 print:border-zinc-300">
                  <span className="text-[10px] text-[#64748B] uppercase block">Hemisphere Involvement</span>
                  <strong className="text-[#103B5C] print:text-black">{wtLoc.hemisphere_involvement}</strong>
                </div>
              </div>

              <div className="overflow-x-auto rounded-lg border border-[#98D9CE]/60 print:border-zinc-300">
                <table className="w-full text-left border-collapse text-[11px] font-mono">
                  <thead className="bg-[#EBF8F6] print:bg-zinc-100 border-b border-[#98D9CE]/60 print:border-zinc-300">
                    <tr className="text-[#103B5C] print:text-black">
                      <th className="py-1.5 px-2.5">Anatomical Region</th>
                      <th className="py-1.5 px-2.5">Hemisphere</th>
                      <th className="py-1.5 px-2.5 text-right">Overlap (cm³)</th>
                      <th className="py-1.5 px-2.5 text-right">Tumor Overlap (%)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#98D9CE]/40 print:divide-zinc-200">
                    {topRegions.map((reg) => (
                      <tr key={reg.region_id}>
                        <td className="py-1.5 px-2.5 font-semibold text-[#103B5C] print:text-black">{reg.region_name}</td>
                        <td className="py-1.5 px-2.5 text-[#475569] print:text-zinc-700">{reg.hemisphere}</td>
                        <td className="py-1.5 px-2.5 text-right tabular-nums">{Number(reg.overlap_cm3).toFixed(3)}</td>
                        <td className="py-1.5 px-2.5 text-right tabular-nums font-bold">{Number(reg.tumor_overlap_pct).toFixed(2)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <p className="text-[10px] font-mono text-[#64748B] print:text-zinc-600 italic">
                Anatomical localization is estimated using atlas-based image registration and AI-generated segmentation. Results are intended for research and educational purposes and require qualified professional review.
              </p>
            </section>
          );
        })()}

        {/* CLINICAL SUMMARY & SIGN-OFF */}
        <section className="space-y-4 pt-2 print:space-y-3 print:pt-1 print:break-inside-avoid">
          <div className="p-4 rounded-xl bg-[#F8FCFB] print:bg-zinc-50 border border-[#98D9CE]/60 print:border-zinc-300 text-xs text-[#111827] print:text-zinc-700 font-sans leading-relaxed space-y-2">
            <span className="font-bold text-[#103B5C] print:text-black uppercase font-mono text-[11px] block">
              Quantitative Volumetric Interpretation
            </span>
            <p className="text-[#475569]">
              {burdenData?.clinical_interpretation?.summary ||
                (loading
                  ? `Computing volumetric compartment interpretation for ${selectedPatientId || 'selected subject'}...`
                  : burdenError || `Quantitative volumetric summary unavailable for ${selectedPatientId || 'selected subject'}.`)}
            </p>
          </div>

          <div className="p-3.5 rounded-lg bg-[#EBF8F6]/60 print:bg-zinc-100 border border-[#98D9CE]/60 print:border-zinc-200 text-[10px] font-mono text-[#103B5C] print:text-zinc-500 leading-normal">
            <strong className="text-[#103B5C] print:text-black font-bold">RESEARCH-USE-ONLY DISCLAIMER:</strong>{' '}
            This quantitative volumetric report was generated by Neuro Resonence AI ({VERIFIED_STAGE3_MODEL.modelName}, {VERIFIED_STAGE3_MODEL.uniqueTrainingPatients.toLocaleString()} directly trained [1,151 dev cohort] / {VERIFIED_STAGE3_MODEL.validationPatients} holdout val). Validation Dice is NOT diagnostic accuracy, independent external testing has not been completed, and this output is not intended for standalone clinical diagnosis.
          </div>

          {/* Radiologist Sign-off Block */}
          <div className="pt-6 print:mt-auto print:pt-8 print:pb-2 print:break-inside-avoid border-t border-[#98D9CE]/60 print:border-zinc-300 grid grid-cols-2 gap-8 text-xs font-mono">
            <div>
              <span className="text-[#64748B] print:text-zinc-500 block text-[10px] uppercase font-bold">Evaluating Researcher / Radiologist</span>
              <div className="h-10 border-b border-[#98D9CE]/60 print:border-zinc-400 mt-2" />
              <span className="text-[10px] text-[#94A3B8] print:text-zinc-500 mt-1 block">Signature &amp; Affiliation</span>
            </div>
            <div>
              <span className="text-[#64748B] print:text-zinc-500 block text-[10px] uppercase font-bold">Verification Date &amp; Institutional Seal</span>
              <div className="h-10 border-b border-[#98D9CE]/60 print:border-zinc-400 mt-2" />
              <span className="text-[10px] text-[#94A3B8] print:text-zinc-500 mt-1 block">Neuro Resonence AI Verification Unit</span>
            </div>
          </div>
        </section>
      </div>
      )}

      {/* 3. CENTERED IN-APP REPORT & PRINT PREVIEW MODAL */}
      {showPreviewModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/60 backdrop-blur-md animate-fadeIn"
          onClick={() => setShowPreviewModal(false)}
        >
          <div
            className="w-full max-w-4xl max-h-[92vh] bg-white rounded-2xl shadow-2xl border border-slate-300 flex flex-col overflow-hidden text-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50 shrink-0">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-[#103B5C]/10 text-[#103B5C]">
                  <FileText className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="text-xs sm:text-sm font-bold text-[#103B5C]">
                    Clinical Volumetric Report Preview
                  </h2>
                  <p className="text-[10px] text-slate-500 font-mono">
                    Subject: {selectedPatientId || 'N/A'} • Model: {activeCheckpointName} ({activeVersion})
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setShowPreviewModal(false);
                    setTimeout(() => window.print(), 200);
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#103B5C] hover:bg-[#0c2c45] text-white text-xs font-bold shadow-xs transition-all cursor-pointer"
                >
                  <Printer className="w-3.5 h-3.5" />
                  <span>Print Document</span>
                </button>
                <button
                  type="button"
                  onClick={() => setShowPreviewModal(false)}
                  className="p-1.5 rounded-xl text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors cursor-pointer"
                  title="Close preview"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 sm:p-6 bg-slate-100/80">
              <div className="w-full max-w-3xl mx-auto bg-white rounded-2xl shadow-xl border border-slate-200 p-6 sm:p-8 space-y-6 mb-6">
                <div className="border-b border-slate-200 pb-5 flex items-start justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <img src="/nrai-logo.png" alt="NRAI" className="w-10 h-10 object-contain" />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-base text-[#103B5C]">Neuro Resonence AI</span>
                        <span className="text-[9px] font-mono uppercase px-2 py-0.5 rounded-full bg-slate-100 text-[#103B5C] font-bold">Research Workstation</span>
                      </div>
                      <p className="text-[11px] text-slate-500">Department of Radiological AI &amp; Neuro-Oncology Computing</p>
                    </div>
                  </div>
                  <div className="text-right font-mono text-[10px] text-slate-500 font-bold space-y-0.5">
                    <div>Doc: <strong className="text-[#103B5C]">NRAI-QUANT-REPORT</strong></div>
                    <div>Generated: {new Date().toLocaleDateString()} {new Date().toLocaleTimeString()}</div>
                    <div>Model: {activeVersion}</div>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono">
                  <div>
                    <span className="text-[9px] text-slate-400 uppercase font-bold block">Subject ID</span>
                    <strong className="text-[#103B5C] truncate block">{selectedPatientId || 'N/A'}</strong>
                  </div>
                  <div>
                    <span className="text-[9px] text-slate-400 uppercase font-bold block">Dimensions</span>
                    <span>{dims ? `${dims[0]} × ${dims[1]} × ${dims[2]}` : (loading ? 'Loading...' : 'Unavailable')}</span>
                  </div>
                  <div>
                    <span className="text-[9px] text-slate-400 uppercase font-bold block">Resolution</span>
                    <span className="text-teal-700">1.0 mm³ Iso</span>
                  </div>
                  <div>
                    <span className="text-[9px] text-slate-400 uppercase font-bold block">Source</span>
                    <span className="text-sky-700 truncate block">{burdenData?.assessment_source_label || segSource}</span>
                  </div>
                </div>

                {/* Volumetric Table (Live-bound from burdenData) */}
                <div className="space-y-2">
                  <h3 className="text-xs font-mono font-bold uppercase text-[#103B5C]">1. Lesion Volumetric Compartments</h3>
                  <div className="rounded-lg border border-slate-200 overflow-hidden text-xs font-mono">
                    <table className="w-full text-left border-collapse">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 text-[11px]">
                        <tr>
                          <th className="py-2 px-3 font-bold">Region</th>
                          <th className="py-2 px-3 font-bold">Volume (cm³)</th>
                          <th className="py-2 px-3 font-bold">Voxels</th>
                          <th className="py-2 px-3 font-bold">Burden</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-[11px]">
                        <tr>
                          <td className="py-2 px-3 font-bold text-[#103B5C]">Whole Tumor (WT)</td>
                          <td className="py-2 px-3 font-bold text-amber-700">{fmtVol(burdenData?.whole_tumor?.volume_cm3)}</td>
                          <td className="py-2 px-3">{fmtInt(burdenData?.whole_tumor?.voxel_count)}</td>
                          <td className="py-2 px-3 font-bold">{fmtIcb}</td>
                        </tr>
                        <tr>
                          <td className="py-2 px-3 font-bold text-[#103B5C]">Tumor Core (TC)</td>
                          <td className="py-2 px-3 font-bold text-rose-700">{fmtVol(burdenData?.tumor_core?.volume_cm3)}</td>
                          <td className="py-2 px-3">{fmtInt(burdenData?.tumor_core?.voxel_count)}</td>
                          <td className="py-2 px-3 font-bold">{fmtShare(burdenData?.tumor_core?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}</td>
                        </tr>
                        <tr>
                          <td className="py-2 px-3 font-bold text-[#103B5C]">Enhancing Tumor (ET)</td>
                          <td className="py-2 px-3 font-bold text-cyan-700">{fmtVol(burdenData?.enhancing_tumor?.volume_cm3)}</td>
                          <td className="py-2 px-3">{fmtInt(burdenData?.enhancing_tumor?.voxel_count)}</td>
                          <td className="py-2 px-3 font-bold">{fmtShare(burdenData?.enhancing_tumor?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}</td>
                        </tr>
                        <tr>
                          <td className="py-2 px-3 font-bold text-[#103B5C]">Peritumoral Edema (ED)</td>
                          <td className="py-2 px-3 font-bold text-teal-700">{fmtVol(burdenData?.subcomponents?.edema?.volume_cm3)}</td>
                          <td className="py-2 px-3">{fmtInt(burdenData?.subcomponents?.edema?.voxel_count)}</td>
                          <td className="py-2 px-3 font-bold">{fmtShare(burdenData?.subcomponents?.edema?.volume_cm3, burdenData?.whole_tumor?.volume_cm3)}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Slices Preview */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-[#103B5C]">
                      2. Multiplanar Slice Overlays
                    </h3>
                    <span className="text-[10px] font-mono text-slate-500 font-bold">
                      Axial, Coronal &amp; Sagittal ({selectedModality.toUpperCase()})
                    </span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs">
                      <div className="bg-slate-50 px-2.5 py-1.5 border-b border-slate-200 text-[10px] font-mono flex items-center justify-between font-bold">
                        <span className="text-[#103B5C]">Axial (Z: {peakAxialSlice})</span>
                        <span className="text-teal-700 text-[9px]">Peak Tumor</span>
                      </div>
                      {renderSliceBox('axial', axialImgUrl, 'Axial')}
                    </div>
                    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs">
                      <div className="bg-slate-50 px-2.5 py-1.5 border-b border-slate-200 text-[10px] font-mono flex items-center justify-between font-bold">
                        <span className="text-[#103B5C]">Coronal (Y: {coronalSlice ?? 'N/A'})</span>
                        <span className="text-slate-500 text-[9px]">Ventricles</span>
                      </div>
                      {renderSliceBox('coronal', coronalImgUrl, 'Coronal')}
                    </div>
                    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs">
                      <div className="bg-slate-50 px-2.5 py-1.5 border-b border-slate-200 text-[10px] font-mono flex items-center justify-between font-bold">
                        <span className="text-[#103B5C]">Sagittal (X: {sagittalSlice ?? 'N/A'})</span>
                        <span className="text-slate-500 text-[9px]">Mid-Hemisphere</span>
                      </div>
                      {renderSliceBox('sagittal', sagittalImgUrl, 'Sagittal')}
                    </div>
                  </div>
                </div>

                {/* Algorithmic Provenance & Specs */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
                    <span className="text-[10px] uppercase font-bold text-[#103B5C] block">Inference Engine</span>
                    <div className="text-[11px] text-slate-600">Model: <strong className="text-[#103B5C]">UNETR ({VERIFIED_STAGE3_MODEL.stateElementsFormatted})</strong></div>
                    <div className="text-[11px] text-slate-600">Checkpoint: <strong className="text-[#103B5C]">{activeCheckpointName} ({activeVersion})</strong></div>
                    <div className="text-[10px] text-slate-400">Footprint: {VERIFIED_STAGE3_MODEL.modelSizeMiB.toFixed(2)} MiB • 1,141 Trained (1,151 Dev Pool)</div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
                    <span className="text-[10px] uppercase font-bold text-[#103B5C] block">
                      {liveCaseMetrics ? 'Live Case Metrics vs GT' : 'Stage 3 Cohort Benchmark (n=100)'}
                    </span>
                    <div className="flex items-center justify-between pt-0.5 text-center">
                      <div>
                        <span className="text-[9px] text-slate-400 block">Mean Dice</span>
                        <strong className="text-teal-700">{((liveCaseMetrics?.mean_dice ?? cohortMeanDice) * 100).toFixed(1)}%</strong>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-400 block">WT Dice</span>
                        <strong className="text-sky-700">{((liveCaseMetrics?.WT_dice ?? cohortWtDice) * 100).toFixed(1)}%</strong>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-400 block">ET Dice</span>
                        <strong className="text-rose-700">{((liveCaseMetrics?.ET_dice ?? cohortEtDice) * 100).toFixed(1)}%</strong>
                      </div>
                    </div>
                    <div className="text-[9px] text-slate-400 pt-0.5">
                      {liveCaseMetrics
                        ? `Stage 3 Cohort Ref: ${(cohortMeanDice * 100).toFixed(1)}% Mean • ${cohortHd95.toFixed(2)} vox finite HD95`
                        : 'Cohort holdout benchmark (Dice measures overlap, not diagnostic certainty)'}
                    </div>
                  </div>
                </div>

                {/* Sign-off */}
                <div className="pt-4 border-t border-slate-200 grid grid-cols-2 gap-6 text-[11px] font-mono text-slate-500">
                  <div>
                    <span className="block text-[9px] uppercase font-bold text-slate-400">Radiologist Evaluation</span>
                    <div className="h-8 border-b border-slate-300 mt-1" />
                    <span className="text-[9px] text-slate-400 block mt-0.5">Signature &amp; Affiliation</span>
                  </div>
                  <div>
                    <span className="block text-[9px] uppercase font-bold text-slate-400">Verification Seal</span>
                    <div className="h-8 border-b border-slate-300 mt-1" />
                    <span className="text-[9px] text-slate-400 block mt-0.5">Neuro Resonence AI Unit</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
      <ReportExportController
        ref={exportControllerRef}
        patientId={selectedPatientId}
        segSource={segSource}
        modality={selectedModality}
        onAuthorizedPrint={(authPayload) => setAuthorizedPrintData(authPayload)}
      />
    </div>
  );
}
