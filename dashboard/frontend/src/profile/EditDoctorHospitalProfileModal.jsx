import React, { useState, useEffect, useRef } from 'react';
import { X, Save, Loader2, CheckCircle2 } from 'lucide-react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import { useClinicalProfile } from './ProfileContext';
import PersonalInformationForm from './PersonalInformationForm';
import ProfessionalInformationForm from './ProfessionalInformationForm';
import HospitalInformationForm from './HospitalInformationForm';
import ProfileReviewSection from './ProfileReviewSection';
import { composeLocationSummary, validateDoctorHospitalProfile } from './profileValidation';
import './profile.css';

const TABS = [
  { id: 'personal', label: '1. Personal' },
  { id: 'professional', label: '2. Professional' },
  { id: 'hospital', label: '3. Hospital & Institution' },
  { id: 'review', label: '4. Review & Save' },
];

export default function EditDoctorHospitalProfileModal() {
  const { user } = useAuthentication();
  const {
    profile,
    hospitalLogoObjectUrl,
    refreshHospitalLogo,
    isSetupModalOpen,
    isEditModalOpen,
    closeSetupModal,
    closeEditModal,
    openProfileModal,
    openSecurityModal,
    saveProfile,
  } = useClinicalProfile();

  const isOpen = isSetupModalOpen || isEditModalOpen;
  const isFirstTimeSetup = isSetupModalOpen && !profile?.is_complete;

  const [activeTab, setActiveTab] = useState('personal');
  const [values, setValues] = useState({
    title: '',
    full_name: '',
    role: '',
    designation: '',
    specialization: '',
    department: '',
    qualifications: '',
    years_of_experience: '',
    medical_registration_number: '',
    institution_name: '',
    institution_type: '',
    institution_address: '',
    city: '',
    state: '',
    country: '',
    postal_code: '',
    institution_location: '',
    official_website: '',
  });
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [saveSuccess, setSaveSuccess] = useState('');
  const [saving, setSaving] = useState(false);
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    setActiveTab('personal');
    setValues({
      title: profile?.title || '',
      full_name: profile?.full_name || user?.fullName || '',
      role: profile?.role || '',
      designation: profile?.designation || '',
      specialization: profile?.specialization || '',
      department: profile?.department || '',
      qualifications: profile?.qualifications || '',
      years_of_experience:
        profile?.years_of_experience !== null && profile?.years_of_experience !== undefined
          ? String(profile.years_of_experience)
          : '',
      medical_registration_number: profile?.medical_registration_number || '',
      institution_name: profile?.institution_name || '',
      institution_type: profile?.institution_type || '',
      institution_address: profile?.institution_address || '',
      city: profile?.city || '',
      state: profile?.state || '',
      country: profile?.country || '',
      postal_code: profile?.postal_code || '',
      institution_location: profile?.institution_location || '',
      official_website: profile?.official_website || '',
    });
    setErrors({});
    setSubmitError('');
    setSaveSuccess('');
    setTimeout(() => closeBtnRef.current?.focus(), 30);

    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        if (isSetupModalOpen) closeSetupModal(null);
        else closeEditModal();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, isSetupModalOpen, profile, user, closeSetupModal, closeEditModal]);

  if (!isOpen) return null;

  const handleChange = (key, val) => {
    setValues((prev) => ({ ...prev, [key]: val }));
    if (errors[key]) setErrors((prev) => ({ ...prev, [key]: '' }));
  };

  const handleCancel = () => {
    if (saving) return;
    if (isSetupModalOpen) {
      closeSetupModal(null);
    } else {
      closeEditModal();
      openProfileModal();
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (saving) return;

    const validationErrors = validateDoctorHospitalProfile(values);
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      setActiveTab('review');
      return;
    }

    setSaving(true);
    setSubmitError('');
    setSaveSuccess('');
    try {
      const yrsTrim = String(values.years_of_experience ?? '').trim();
      const payload = {
        title: values.title || '',
        full_name: values.full_name.trim(),
        role: values.role,
        designation: values.designation.trim(),
        specialization: values.specialization.trim(),
        department: values.department.trim(),
        qualifications: values.qualifications.trim(),
        years_of_experience: yrsTrim === '' ? null : Number(yrsTrim),
        medical_registration_number: values.medical_registration_number.trim(),
        institution_name: values.institution_name.trim(),
        institution_type: values.institution_type,
        institution_address: values.institution_address.trim(),
        city: values.city.trim(),
        state: values.state.trim(),
        country: values.country.trim(),
        postal_code: values.postal_code.trim(),
        institution_location: composeLocationSummary(values),
        official_website: values.official_website.trim(),
      };

      const updated = await saveProfile(payload);
      setSaveSuccess('Doctor & Hospital Profile saved successfully.');
      setTimeout(() => {
        if (isSetupModalOpen) {
          closeSetupModal(updated);
        } else {
          closeEditModal();
          openProfileModal();
        }
      }, 300);
    } catch (err) {
      setSubmitError(err?.message || 'Failed to save Doctor & Hospital Profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="nrai-profile-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) handleCancel();
      }}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="nrai-edit-dhp-title"
        className="nrai-profile-modal"
      >
        <div className="nrai-profile-header">
          <div className="flex items-center gap-2.5 min-w-0">
            <img src="/nrai-logo.png" alt="Neuro Resonence AI" className="w-8 h-8 object-contain shrink-0" />
            <div className="min-w-0">
              <h2 id="nrai-edit-dhp-title" className="text-base font-bold text-[#103B5C] leading-tight">
                {isFirstTimeSetup ? 'Complete Doctor & Hospital Profile' : 'Edit Doctor & Hospital Profile'}
              </h2>
              <p className="text-xs text-slate-700 truncate">
                Professional Healthcare Workspace — Self-Reported Credentials &amp; Affiliation
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={handleCancel}
            className="nrai-auth-close"
            aria-label="Close profile editor"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="nrai-profile-body space-y-4">
          {/* 4-Section Navigation Tabs */}
          <div className="flex flex-wrap gap-2 pb-2 border-b border-[#111111]/20" role="tablist">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`nrai-profile-tab ${
                  activeTab === tab.id ? 'nrai-profile-tab-active' : 'nrai-profile-tab-idle'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Active Section Content */}
          {activeTab === 'personal' && (
            <PersonalInformationForm
              values={values}
              errors={errors}
              user={user}
              onChange={handleChange}
              onManagePhoto={() => {
                if (isSetupModalOpen) closeSetupModal(null);
                else closeEditModal();
                openSecurityModal();
              }}
            />
          )}

          {activeTab === 'professional' && (
            <ProfessionalInformationForm
              values={values}
              errors={errors}
              onChange={handleChange}
            />
          )}

          {activeTab === 'hospital' && (
            <HospitalInformationForm
              values={values}
              errors={errors}
              hospitalLogoObjectUrl={hospitalLogoObjectUrl}
              onChange={handleChange}
              onLogoChanged={refreshHospitalLogo}
            />
          )}

          {activeTab === 'review' && (
            <ProfileReviewSection values={values} errors={errors} />
          )}

          {submitError && (
            <div className="p-2.5 rounded-lg bg-red-50 border border-red-700 text-xs text-red-800">
              {submitError}
            </div>
          )}

          {saveSuccess && (
            <div className="p-2.5 rounded-lg bg-[#E2F7F2] border border-[#0F766E] text-xs text-[#0F766E] flex items-center gap-2 font-bold">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{saveSuccess}</span>
            </div>
          )}

          {/* Footer Navigation & Save */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[#111111]/20">
            <div className="flex items-center gap-2">
              {activeTab !== 'personal' && (
                <button
                  type="button"
                  onClick={() => {
                    const idx = TABS.findIndex((t) => t.id === activeTab);
                    if (idx > 0) setActiveTab(TABS[idx - 1].id);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-white border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-slate-100 cursor-pointer"
                >
                  Previous
                </button>
              )}
              {activeTab !== 'review' && (
                <button
                  type="button"
                  onClick={() => {
                    const idx = TABS.findIndex((t) => t.id === activeTab);
                    if (idx < TABS.length - 1) setActiveTab(TABS[idx + 1].id);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-[#E2F7F2] border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-[#D1F2EA] cursor-pointer"
                >
                  Next Section
                </button>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={saving}
                onClick={handleCancel}
                className="px-4 py-2 rounded-lg bg-white border border-[#111111] text-xs font-bold text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#103B5C] text-white border border-[#111111] text-xs font-bold hover:bg-[#0c2c45] disabled:opacity-60 cursor-pointer"
              >
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                <span>{saving ? 'Saving...' : 'Save Changes'}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
