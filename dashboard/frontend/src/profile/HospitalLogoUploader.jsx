import React, { useRef, useState } from 'react';
import { Upload, Trash2, Building2, Loader2 } from 'lucide-react';
import { useAuthentication } from '../authentication/AuthenticationContext';
import { uploadHospitalLogo, deleteHospitalLogo } from './profileService';

const ALLOWED_TYPES = ['image/png', 'image/jpeg', 'image/webp'];
const MAX_BYTES = 1024 * 1024; // 1 MiB

export default function HospitalLogoUploader({ logoUrl, onLogoChanged }) {
  const { getToken } = useAuthentication();
  const fileInputRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    if (!ALLOWED_TYPES.includes(file.type)) {
      setError('Invalid format. Please upload a PNG, JPG, or WebP image.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setError('Logo file must be 1 MiB or smaller.');
      return;
    }

    setBusy(true);
    setError('');
    try {
      const token = await getToken();
      if (!token) throw new Error('Authentication session expired. Please sign in again.');
      await uploadHospitalLogo(token, file);
      if (typeof onLogoChanged === 'function') {
        await onLogoChanged();
      }
    } catch (err) {
      setError(err?.message || 'Failed to upload hospital logo.');
    } finally {
      setBusy(false);
    }
  };

  const handleRemove = async () => {
    setBusy(true);
    setError('');
    try {
      const token = await getToken();
      if (!token) throw new Error('Authentication session expired. Please sign in again.');
      await deleteHospitalLogo(token);
      if (typeof onLogoChanged === 'function') {
        await onLogoChanged();
      }
    } catch (err) {
      setError(err?.message || 'Failed to remove hospital logo.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="nrai-profile-card space-y-2">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-lg border border-[#111111] bg-[#F4FCFA] flex items-center justify-center overflow-hidden shrink-0">
            {logoUrl ? (
              <img src={logoUrl} alt="Hospital Logo Preview" className="w-full h-full object-contain p-1 bg-white" />
            ) : (
              <Building2 className="w-5 h-5 text-[#103B5C]" />
            )}
          </div>
          <div>
            <div className="text-xs font-bold text-[#103B5C]">Hospital / Institution Logo (Optional)</div>
            <p className="text-[11px] text-slate-600">
              PNG, JPG, or WebP up to 1 MiB. Stored securely per account for report headers.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={handleFileChange}
            className="hidden"
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#111111] text-xs font-bold text-[#103B5C] hover:bg-[#E2F7F2] disabled:opacity-60 cursor-pointer"
          >
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
            <span>{logoUrl ? 'Replace Logo' : 'Upload Logo'}</span>
          </button>

          {logoUrl && (
            <button
              type="button"
              disabled={busy}
              onClick={handleRemove}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white border border-[#111111] text-xs font-bold text-red-700 hover:bg-red-50 disabled:opacity-60 cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Remove</span>
            </button>
          )}
        </div>
      </div>

      {error && <p className="text-xs text-red-700">{error}</p>}
    </div>
  );
}
