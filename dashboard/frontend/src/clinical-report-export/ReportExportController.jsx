import React, { useState, useCallback, useEffect, forwardRef, useImperativeHandle } from 'react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import { useReportAuthentication } from '../authentication/useReportAuthentication';
import { useClinicalProfile } from '../profile/ProfileContext';
import PatientReportDetailsModal from './PatientReportDetailsModal';
import ReportExportPreview from './ReportExportPreview';
import { authorizeReportPrint, downloadAuthorizedReportPdf } from './reportExportService';

const ReportExportController = forwardRef(function ReportExportController(
  { patientId, segSource, modality, onAuthorizedPrint },
  ref
) {
  const { isSignedIn, getToken } = useAuthentication();
  const { ensureAuthenticatedForExport } = useReportAuthentication();
  const { profile, hospitalLogoObjectUrl, refreshProfile, openSetupModal } = useClinicalProfile();

  const [exportMode, setExportMode] = useState(null); // 'pdf' | 'print'
  const [step, setStep] = useState('idle'); // 'idle' | 'patient' | 'preview'
  const [patientDetails, setPatientDetails] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');

  const clearWorkflow = useCallback(() => {
    setStep('idle');
    setExportMode(null);
    setPatientDetails(null);
    setExporting(false);
    setError('');
  }, []);

  // Clear temporary patient details immediately on sign out
  useEffect(() => {
    if (!isSignedIn) {
      clearWorkflow();
    }
  }, [isSignedIn, clearWorkflow]);

  const executeExport = useCallback(
    async (mode, detailsOrNull = null) => {
      setExporting(true);
      setError('');
      try {
        const token = await getToken();
        if (!token) {
          throw new Error('Authentication session expired. Please sign in again.');
        }
        const payload = {
          patient_id: patientId,
          seg_source: segSource || 'prediction',
          modality: (modality || 'flair').toLowerCase(),
          patient_details: detailsOrNull,
        };

        if (mode === 'pdf') {
          const blob = await downloadAuthorizedReportPdf(token, payload);
          const url = window.URL.createObjectURL(blob);
          const link = document.createElement('a');
          link.href = url;
          link.download = 'neuro-resonence-clinical-report.pdf';
          document.body.appendChild(link);
          link.click();
          link.remove();
          window.URL.revokeObjectURL(url);
          clearWorkflow();
        } else {
          const authRes = await authorizeReportPrint(token, payload);
          if (typeof onAuthorizedPrint === 'function') {
            onAuthorizedPrint(authRes);
          }
          clearWorkflow();
          setTimeout(() => {
            window.print();
          }, 120);
        }
      } catch (err) {
        const status = err?.response?.status || err?.status;
        const detail = err?.response?.data?.detail || err?.message || 'Authorized export failed.';
        if (!detailsOrNull && status === 400 && detail.toLowerCase().includes('patient information')) {
          setExporting(false);
          setExportMode(mode);
          setStep('patient');
          return;
        }
        setError(detail);
        setExporting(false);
      }
    },
    [getToken, patientId, segSource, modality, onAuthorizedPrint, clearWorkflow]
  );

  const proceedAfterAuth = useCallback(
    async (mode) => {
      let currentProfile = profile;
      if (!currentProfile) {
        currentProfile = await refreshProfile();
      }
      if (!currentProfile || !currentProfile.is_complete) {
        openSetupModal(() => {
          executeExport(mode, null);
        });
        return;
      }
      await executeExport(mode, null);
    },
    [profile, refreshProfile, openSetupModal, executeExport]
  );

  const startProtectedExport = useCallback(
    (mode) => {
      setError('');
      ensureAuthenticatedForExport(() => {
        proceedAfterAuth(mode);
      });
    },
    [ensureAuthenticatedForExport, proceedAfterAuth]
  );

  useImperativeHandle(
    ref,
    () => ({
      startDownloadPdf: () => startProtectedExport('pdf'),
      startPrint: () => startProtectedExport('print'),
    }),
    [startProtectedExport]
  );

  const handleConfirmExport = async () => {
    if (!patientDetails || !exportMode) return;
    await executeExport(exportMode, patientDetails);
  };

  return (
    <>
      <PatientReportDetailsModal
        isOpen={step === 'patient'}
        onCancel={clearWorkflow}
        onContinue={(details) => {
          setPatientDetails(details);
          setStep('preview');
        }}
      />
      <ReportExportPreview
        isOpen={step === 'preview'}
        mode={exportMode}
        caseId={patientId}
        profile={profile}
        hospitalLogoUrl={hospitalLogoObjectUrl}
        patientDetails={patientDetails}
        exporting={exporting}
        error={error}
        onBack={() => setStep('patient')}
        onCancel={clearWorkflow}
        onConfirmExport={handleConfirmExport}
      />
    </>
  );
});

export default ReportExportController;
