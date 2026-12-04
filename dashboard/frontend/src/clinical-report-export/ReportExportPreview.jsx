import React, { useEffect, useRef } from 'react';
import { X, Download, Printer, Loader2 } from 'lucide-react';
import './reportExport.css';

export default function ReportExportPreview({
  isOpen,
  mode,
  caseId,
  profile,
  hospitalLogoUrl,
  patientDetails,
  exporting,
  error,
  onBack,
  onCancel,
  onConfirmExport,
}) {
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    setTimeout(() => closeBtnRef.current?.focus(), 30);
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onCancel();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onCancel]);

  if (!isOpen || !profile || !patientDetails) return null;

  const nowStr = new Date().toLocaleString();

  return (
    <div
      className="nrai-export-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel();
      }}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="nrai-export-preview-title"
        className="nrai-export-modal nrai-export-modal-preview"
      >
        <div className="nrai-export-header">
          <div>
            <h2 id="nrai-export-preview-title" className="text-base font-bold text-[#103B5C]">
              Personalized Report Export Preview
            </h2>
            <p className="text-xs text-slate-700">
              Confirm institutional header, patient details, and prepared-by attribution before {mode === 'pdf' ? 'downloading PDF' : 'printing'}
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onCancel}
            className="nrai-auth-close"
            aria-label="Close export preview"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="nrai-export-body space-y-4">
          {/* Print-friendly white preview card */}
          <div className="bg-white border border-[#111111] rounded-xl p-5 space-y-4 text-xs text-[#111827]">
            <div className="text-center border-b border-slate-300 pb-3 space-y-1">
              {hospitalLogoUrl && (
                <img
                  src={hospitalLogoUrl}
                  alt="Institution Logo"
                  className="w-12 h-12 object-contain mx-auto mb-1"
                />
              )}
              <div className="text-base font-bold text-[#103B5C]">{profile.institution_name}</div>
              <div className="text-xs text-slate-600">{profile.institution_location}</div>
              <div className="text-sm font-bold text-black pt-2">Clinical MRI Analysis Report</div>
              <div className="text-[11px] italic text-[#0F766E]">Powered by Neuro Resonence AI</div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-300 space-y-1">
                <div className="font-bold text-[#103B5C] uppercase text-[10px]">Patient Information</div>
                <div><strong>Patient Name:</strong> {patientDetails.patient_name}</div>
                <div><strong>Patient Age:</strong> {patientDetails.patient_age} years</div>
                <div><strong>Patient Gender:</strong> {patientDetails.patient_gender}</div>
                <div><strong>Case ID:</strong> {caseId || 'Unavailable'}</div>
                <div><strong>Report Date &amp; Time:</strong> {nowStr}</div>
              </div>

              <div className="p-3 rounded-lg bg-slate-50 border border-slate-300 space-y-1">
                <div className="font-bold text-[#103B5C] uppercase text-[10px]">Prepared By (Self-Reported)</div>
                <div><strong>Full Name:</strong> {profile.display_name || profile.full_name}</div>
                <div><strong>Designation:</strong> {profile.designation}</div>
                <div><strong>Specialization:</strong> {profile.specialization}</div>
                {profile.department && <div><strong>Department:</strong> {profile.department}</div>}
                {profile.qualifications && <div><strong>Qualifications:</strong> {profile.qualifications} (Self-Reported)</div>}
                {profile.medical_registration_number && (
                  <div><strong>Reg. No. (Self-Reported):</strong> {profile.medical_registration_number}</div>
                )}
                <div><strong>Hospital / Institution:</strong> {profile.institution_name}</div>
              </div>
            </div>

            <p className="text-[11px] italic text-slate-600 border-t border-slate-200 pt-2">
              Research-Use-Only Notice: AI-generated findings require qualified clinical review and are not independently validated medical diagnoses.
            </p>
          </div>

          {error && (
            <div className="p-2.5 rounded-lg bg-red-50 border border-red-700 text-xs text-red-800">
              {error}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#111111]/20">
            <button
              type="button"
              onClick={onBack}
              disabled={exporting}
              className="px-3.5 py-2 rounded-xl bg-white border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-slate-100 cursor-pointer"
            >
              Edit Patient Details
            </button>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onCancel}
                disabled={exporting}
                className="px-3.5 py-2 rounded-xl bg-white border border-[#111111] text-xs font-bold text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={onConfirmExport}
                disabled={exporting}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#103B5C] text-white border border-[#111111] text-xs font-bold hover:bg-[#0c2c45] disabled:opacity-60 cursor-pointer"
              >
                {exporting ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : mode === 'pdf' ? (
                  <Download className="w-3.5 h-3.5" />
                ) : (
                  <Printer className="w-3.5 h-3.5" />
                )}
                <span>
                  {exporting
                    ? 'Authorizing...'
                    : mode === 'pdf'
                    ? 'Confirm & Download PDF'
                    : 'Confirm & Print Report'}
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
