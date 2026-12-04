import React from 'react';
import { INSTITUTION_TYPES } from './profileValidation';
import HospitalLogoUploader from './HospitalLogoUploader';

export default function HospitalInformationForm({
  values,
  errors,
  hospitalLogoObjectUrl,
  onChange,
  onLogoChanged,
}) {
  return (
    <div className="space-y-3">
      <HospitalLogoUploader logoUrl={hospitalLogoObjectUrl} onLogoChanged={onLogoChanged} />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="nrai-edit-inst-name" className="block text-xs font-bold text-[#103B5C] mb-1">
            Hospital / Institution Name *
          </label>
          <input
            id="nrai-edit-inst-name"
            type="text"
            value={values.institution_name}
            onChange={(e) => onChange('institution_name', e.target.value)}
            placeholder="e.g., Apollo Hospitals or Independent Research"
            className="nrai-profile-input"
            required
          />
          {errors.institution_name && <p className="text-xs text-red-700 mt-1">{errors.institution_name}</p>}
        </div>

        <div>
          <label htmlFor="nrai-edit-inst-type" className="block text-xs font-bold text-[#103B5C] mb-1">
            Institution Type *
          </label>
          <select
            id="nrai-edit-inst-type"
            value={values.institution_type}
            onChange={(e) => onChange('institution_type', e.target.value)}
            className="nrai-profile-input"
            required
          >
            <option value="">Select institution type...</option>
            {INSTITUTION_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          {errors.institution_type && <p className="text-xs text-red-700 mt-1">{errors.institution_type}</p>}
        </div>
      </div>

      <div>
        <label htmlFor="nrai-edit-address" className="block text-xs font-bold text-[#103B5C] mb-1">
          Street Address (Optional)
        </label>
        <input
          id="nrai-edit-address"
          type="text"
          value={values.institution_address}
          onChange={(e) => onChange('institution_address', e.target.value)}
          placeholder="Hospital or campus street address"
          className="nrai-profile-input"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="nrai-edit-city" className="block text-xs font-bold text-[#103B5C] mb-1">
            City
          </label>
          <input
            id="nrai-edit-city"
            type="text"
            value={values.city}
            onChange={(e) => onChange('city', e.target.value)}
            placeholder="e.g., Bengaluru"
            className="nrai-profile-input"
          />
        </div>

        <div>
          <label htmlFor="nrai-edit-state" className="block text-xs font-bold text-[#103B5C] mb-1">
            State / Province
          </label>
          <input
            id="nrai-edit-state"
            type="text"
            value={values.state}
            onChange={(e) => onChange('state', e.target.value)}
            placeholder="e.g., Karnataka"
            className="nrai-profile-input"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label htmlFor="nrai-edit-country" className="block text-xs font-bold text-[#103B5C] mb-1">
            Country
          </label>
          <input
            id="nrai-edit-country"
            type="text"
            value={values.country}
            onChange={(e) => onChange('country', e.target.value)}
            placeholder="e.g., India"
            className="nrai-profile-input"
          />
        </div>

        <div>
          <label htmlFor="nrai-edit-postal" className="block text-xs font-bold text-[#103B5C] mb-1">
            Postal Code (Optional)
          </label>
          <input
            id="nrai-edit-postal"
            type="text"
            value={values.postal_code}
            onChange={(e) => onChange('postal_code', e.target.value)}
            placeholder="e.g., 560001"
            className="nrai-profile-input"
          />
        </div>

        <div>
          <label htmlFor="nrai-edit-loc" className="block text-xs font-bold text-[#103B5C] mb-1">
            Location Summary *
          </label>
          <input
            id="nrai-edit-loc"
            type="text"
            value={values.institution_location}
            onChange={(e) => onChange('institution_location', e.target.value)}
            placeholder="City, Country or Remote"
            className="nrai-profile-input"
          />
        </div>
      </div>
      {errors.institution_location && (
        <p className="text-xs text-red-700">{errors.institution_location}</p>
      )}

      <div>
        <label htmlFor="nrai-edit-website" className="block text-xs font-bold text-[#103B5C] mb-1">
          Official Hospital / Institution Website (Optional)
        </label>
        <input
          id="nrai-edit-website"
          type="url"
          value={values.official_website}
          onChange={(e) => onChange('official_website', e.target.value)}
          placeholder="https://www.hospital-example.org"
          className="nrai-profile-input"
        />
        {errors.official_website && <p className="text-xs text-red-700 mt-1">{errors.official_website}</p>}
      </div>
    </div>
  );
}
