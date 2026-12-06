"""Authorized patient report retrieval, deterministic lookup, and rich block builders."""

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import httpx
from fastapi import HTTPException, status

from app.core.config import Settings
from app.schemas.chat import RichBlockType, RichContentBlock
from app.schemas.report import (
    AnatomicalLocalization,
    MeasurementValue,
    PatientReport,
    SegmentationMetrics,
    SubregionMeasurements,
    TumorDimensions,
)
from app.security.auth import UserContext


class ReportNotReadyError(HTTPException):
    """Raised when a case exists and is authorized, but analysis is incomplete/deleted/invalid."""

    def __init__(self, detail: str = "No patient report is currently available. Please upload an MRI scan and complete the analysis to access patient-specific information.") -> None:
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=detail)


class ReportService:
    """Loads synthetic/provisional MRI reports and enforces case-level authorization."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.reports_dir: Optional[Path] = (
            settings.synthetic_reports_dir
            if (settings.app_env != "production" and settings.synthetic_reports_dir is not None)
            else None
        )
        self._reports: Dict[str, PatientReport] = {}
        self._real_cache: Dict[Tuple[str, str], Tuple[float, PatientReport]] = {}
        self._real_cache_ttl_sec: float = 60.0
        self.reload()

    def invalidate_cache(
        self, user_id: Optional[str] = None, case_id: Optional[str] = None
    ) -> None:
        """Invalidate short-lived real report cache isolated by user_id and case_id."""
        if user_id is None and case_id is None:
            self._real_cache.clear()
            return
        keys = [
            k
            for k in self._real_cache
            if (user_id is None or k[0] == user_id)
            and (case_id is None or k[1] == case_id)
        ]
        for k in keys:
            del self._real_cache[k]

    def reload(self) -> None:
        self._reports.clear()
        if not self.reports_dir or not self.reports_dir.exists():
            return
        for path in sorted(self.reports_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            report = PatientReport(**data)
            self._reports[report.case_id] = report

    def list_accessible_cases(self, user: UserContext) -> List[Dict[str, object]]:
        """List only cases the caller is authorized to view."""
        if not user.is_authenticated:
            return []
        result = []
        for report in self._reports.values():
            if user.user_id in report.authorized_user_ids:
                result.append(
                    {
                        "case_id": report.case_id,
                        "report_id": report.report_id,
                        "patient_name": report.patient_name,
                        "analysis_date": report.analysis_date,
                        "is_synthetic": report.is_synthetic,
                        "provenance_label": report.provenance_label,
                        "analysis_status": report.analysis_status,
                        "report_valid": report.report_valid,
                    }
                )
        return result

    def _fetch_real_report(
        self, case_id: str, user: UserContext
    ) -> Tuple[Optional[PatientReport], str]:
        """Read-only adapter querying the main Neuro Resonence AI backend with caller's Clerk JWT."""
        if str(case_id).startswith("BraTS"):
            return None, "not_found"
        base_url = (self.settings.main_backend_url or "").strip().rstrip("/")
        if not base_url or not user.is_authenticated or not user.raw_token:
            return None, "unauthenticated" if not user.is_authenticated else "not_found"

        cache_key = (user.user_id, case_id)
        cached = self._real_cache.get(cache_key)
        if cached is not None:
            ts, cached_report = cached
            if (time.monotonic() - ts) < self._real_cache_ttl_sec:
                return cached_report, "ok"
            del self._real_cache[cache_key]

        headers = {"Authorization": f"Bearer {user.raw_token}"}
        patient_case: Optional[Dict[str, Any]] = None
        patient_info_status: int = 404
        burden: Optional[Dict[str, Any]] = None
        burden_status: int = 404
        used_seg_source = "prediction"

        try:
            with httpx.Client(timeout=6.0) as client:
                # 1. Fetch case-specific Patient Information bound to this case_id & owner_user_id
                p_resp = client.get(
                    f"{base_url}/api/cases/{case_id}/patient-info",
                    headers=headers,
                )
                patient_info_status = p_resp.status_code
                if patient_info_status == 401:
                    return None, "unauthenticated"
                if patient_info_status == 403:
                    return None, "unauthorized"
                if patient_info_status == 200:
                    patient_case = p_resp.json().get("patient_case") or None

                # 2. Fetch authorized volumetric tumor burden
                resp = client.get(
                    f"{base_url}/api/patients/{case_id}/tumor-burden",
                    params={"seg_source": "prediction"},
                    headers=headers,
                )
                burden_status = resp.status_code
                if burden_status == 401:
                    return None, "unauthenticated"
                if burden_status == 403:
                    return None, "unauthorized"
                if burden_status == 200:
                    data = resp.json()
                    if data.get("success") and data.get("has_segmentation"):
                        burden = data

                if burden is None:
                    if patient_case is not None:
                        patient_only_report = PatientReport(
                            report_id=f"NRAI-{case_id}",
                            case_id=case_id,
                            authorized_user_ids=[user.user_id],
                            analysis_status=str(patient_case.get("analysis_status") or "patient_info_saved"),
                            report_valid=False,
                            is_synthetic=False,
                            provenance_label="NEURO_RESONENCE_AI_PATIENT_CASE",
                            patient_name=patient_case.get("patient_name"),
                            patient_age=patient_case.get("patient_age"),
                            patient_sex=patient_case.get("patient_gender"),
                            patient_ref_id=patient_case.get("patient_ref_id") or None,
                            analysis_date=patient_case.get("exam_date") or None,
                            clinical_indication=patient_case.get("clinical_indication") or None,
                            referring_physician=patient_case.get("referring_physician") or None,
                            clinical_notes=patient_case.get("clinical_notes") or None,
                        )
                        return patient_only_report, "patient_only"
                    if patient_info_status == 404 and burden_status == 404:
                        return None, "not_found"
                    return None, "incomplete"

                loc_data: Optional[Dict[str, Any]] = None
                try:
                    loc_resp = client.get(
                        f"{base_url}/api/localization/{case_id}",
                        params={"seg_source": used_seg_source},
                        headers=headers,
                    )
                    if loc_resp.status_code == 200:
                        loc_json = loc_resp.json()
                        if loc_json.get("success") and loc_json.get("reliable"):
                            loc_data = loc_json
                except Exception:
                    loc_data = None
        except Exception:
            return None, "not_found"

        wt = burden.get("whole_tumor") or {}
        tc = burden.get("tumor_core") or {}
        et = burden.get("enhancing_tumor") or {}
        ext = wt.get("extent_mm") or {}

        localization_obj: Optional[AnatomicalLocalization] = None
        report_metadata: Dict[str, str] = {}
        if loc_data and loc_data.get("reliable"):
            comps = loc_data.get("compartments") or {}
            wt_comp = comps.get("wt") or {}
            tc_comp = comps.get("tc") or {}
            et_comp = comps.get("et") or {}

            def _extract_region_name(reg: Any) -> Optional[str]:
                if isinstance(reg, dict):
                    return reg.get("region_name") or reg.get("name")
                return str(reg) if reg else None

            primary_name = _extract_region_name(wt_comp.get("primary_region"))
            raw_regions = wt_comp.get("regions") or []
            mapped_regions = [
                r
                for r in raw_regions
                if isinstance(r, dict)
                and (r.get("region_id", -1) != 0)
                and (r.get("region_name") or r.get("name"))
            ]
            regions_list = [
                str(r.get("region_name") or r.get("name")) for r in mapped_regions
            ]
            localization_obj = AnatomicalLocalization(
                primary_location=primary_name or (regions_list[0] if regions_list else "Not specified"),
                hemisphere=wt_comp.get("hemisphere_involvement") or "Not specified",
                affected_regions=regions_list[:8],
                localization_confidence="reliable",
                status="available" if (primary_name or regions_list) else "missing",
            )
            report_metadata["localization_details_json"] = json.dumps(
                {
                    "reliable": True,
                    "hemisphere": wt_comp.get("hemisphere_involvement"),
                    "wt_primary": primary_name,
                    "tc_primary": _extract_region_name(tc_comp.get("primary_region")),
                    "et_primary": _extract_region_name(et_comp.get("primary_region")),
                    "regions": [
                        {
                            "region_name": r.get("region_name") or r.get("name"),
                            "hemisphere": r.get("hemisphere"),
                            "category": r.get("category"),
                            "overlap_cm3": r.get("overlap_cm3"),
                            "tumor_overlap_pct": r.get("tumor_overlap_pct"),
                            "structure_overlap_pct": r.get("structure_overlap_pct"),
                        }
                        for r in mapped_regions[:8]
                    ],
                }
            )
        else:
            localization_obj = AnatomicalLocalization(
                primary_location=None,
                hemisphere=None,
                affected_regions=[],
                localization_confidence="unavailable_or_unreliable",
                status="missing",
            )

        spatial = burden.get("spatial_metadata") or {}
        if spatial.get("voxel_spacing_mm"):
            report_metadata["voxel_spacing_mm"] = str(spatial.get("voxel_spacing_mm"))
        if spatial.get("dimensions"):
            report_metadata["volume_dimensions"] = str(spatial.get("dimensions"))

        report = PatientReport(
            report_id=f"NRAI-{case_id}",
            case_id=case_id,
            authorized_user_ids=[user.user_id],
            analysis_status="completed",
            report_valid=True,
            is_synthetic=False,
            provenance_label="NEURO_RESONENCE_AI_REPORT",
            patient_name=(patient_case or {}).get("patient_name"),
            patient_age=(patient_case or {}).get("patient_age"),
            patient_sex=(patient_case or {}).get("patient_gender"),
            patient_ref_id=(patient_case or {}).get("patient_ref_id") or None,
            analysis_date=(patient_case or {}).get("exam_date") or None,
            clinical_indication=(patient_case or {}).get("clinical_indication") or None,
            referring_physician=(patient_case or {}).get("referring_physician") or None,
            clinical_notes=(patient_case or {}).get("clinical_notes") or None,
            total_tumor_volume=MeasurementValue(
                value=wt.get("volume_cm3"),
                unit="cm³",
                status="available" if wt.get("volume_cm3") is not None else "missing",
            ),
            tumor_dimensions=TumorDimensions(
                length_mm=ext.get("sagittal_x"),
                width_mm=ext.get("coronal_y"),
                height_mm=ext.get("axial_z"),
                unit="mm",
                status="available" if ext else "missing",
            ),
            subregions=SubregionMeasurements(
                whole_tumor=MeasurementValue(
                    value=wt.get("volume_cm3"),
                    unit="cm³",
                    status="available" if wt.get("volume_cm3") is not None else "missing",
                ),
                tumor_core=MeasurementValue(
                    value=tc.get("volume_cm3"),
                    unit="cm³",
                    status="available" if tc.get("volume_cm3") is not None else "missing",
                ),
                enhancing_tumor=MeasurementValue(
                    value=et.get("volume_cm3"),
                    unit="cm³",
                    status="available" if et.get("volume_cm3") is not None else "missing",
                ),
            ),
            anatomical_localization=localization_obj,
            segmentation_metrics=SegmentationMetrics(
                model_name=str(
                    burden.get("checkpoint_identifier")
                    or "Adaptive Self-Distillation UNETR (Stage 3)"
                )
            ),
            existing_summary=(burden.get("clinical_interpretation") or {}).get("summary"),
            metadata=report_metadata,
        )
        self._real_cache[cache_key] = (time.monotonic(), report)
        return report, "ok"

    def get_authorized_report(self, case_id: str, user: UserContext) -> PatientReport:
        """Fetch a report only if authenticated, authorized, completed, and valid."""
        if not user.is_authenticated:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication is required to access patient MRI reports.",
            )
        report = self._reports.get(case_id)
        if report is None:
            real_report, reason = self._fetch_real_report(case_id, user)
            if reason == "ok" and real_report is not None:
                return real_report
            if reason == "unauthenticated":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication is required to access patient MRI reports.",
                )
            if reason == "unauthorized":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to access this patient case.",
                )
            if reason == "incomplete":
                raise ReportNotReadyError()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Report for case '{case_id}' was not found.",
            )
        if report.case_id != case_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Report for case '{case_id}' was not found.",
            )
        if user.user_id not in report.authorized_user_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this patient case.",
            )
        if report.analysis_status != "completed" or not report.report_valid:
            raise ReportNotReadyError()
        return report

    def try_get_case_context(
        self, case_id: Optional[str], user: UserContext
    ) -> Tuple[Optional[PatientReport], str]:
        """Return (report_or_patient_only, status) including 'patient_only' when MRI analysis is incomplete."""
        if not case_id:
            return None, "no_case"
        if not user.is_authenticated:
            return None, "unauthenticated"
        report = self._reports.get(case_id)
        if report is None:
            return self._fetch_real_report(case_id, user)
        if report.case_id != case_id:
            return None, "not_found"
        if user.user_id not in report.authorized_user_ids:
            return None, "unauthorized"
        if report.analysis_status != "completed" or not report.report_valid:
            return None, "incomplete"
        return report, "ok"

    def try_get_valid_report(
        self, case_id: Optional[str], user: UserContext
    ) -> Tuple[Optional[PatientReport], str]:
        """Non-throwing check for valid, completed, authorized report.

        Returns (report, reason_code) where reason_code is one of:
        'ok' | 'no_case' | 'unauthenticated' | 'not_found' | 'unauthorized' | 'incomplete'
        """
        report, status_code = self.try_get_case_context(case_id, user)
        if status_code == "patient_only":
            return None, "incomplete"
        return report, status_code

    def build_rich_blocks(self, report: PatientReport) -> List[RichContentBlock]:
        """Build structured UI blocks directly from verified report fields."""
        blocks: List[RichContentBlock] = []

        # Summary card
        blocks.append(
            RichContentBlock(
                type=RichBlockType.REPORT_SUMMARY_CARD,
                title="MRI Analysis Report Summary",
                data={
                    "report_id": report.report_id,
                    "case_id": report.case_id,
                    "provenance_label": report.provenance_label,
                    "is_synthetic": report.is_synthetic,
                    "analysis_date": report.analysis_date or "Not specified",
                    "modality": report.modality,
                    "primary_location": (
                        report.anatomical_localization.primary_location
                        if report.anatomical_localization
                        else "Not specified"
                    ),
                    "total_volume": (
                        f"{report.total_tumor_volume.value} {report.total_tumor_volume.unit}"
                        if report.total_tumor_volume and report.total_tumor_volume.value is not None
                        else "Unavailable"
                    ),
                    "classification_label": (
                        report.classification.predicted_label
                        if report.classification and report.classification.predicted_label
                        else "Unavailable"
                    ),
                },
            )
        )

        # Measurement table
        rows = []
        if report.total_tumor_volume:
            v = report.total_tumor_volume
            rows.append({
                "metric": "Total Tumor Volume",
                "value": f"{v.value} {v.unit}" if v.value is not None else "Missing",
                "status": v.status,
            })
        if report.tumor_dimensions:
            d = report.tumor_dimensions
            dims = [
                f"{d.length_mm} {d.unit}" if d.length_mm is not None else "Missing",
                f"{d.width_mm} {d.unit}" if d.width_mm is not None else "Missing",
                f"{d.height_mm} {d.unit}" if d.height_mm is not None else "Missing",
            ]
            rows.append({
                "metric": "Dimensions (L × W × H)",
                "value": " × ".join(dims),
                "status": d.status,
            })
        if report.subregions:
            for label, sub in [
                ("Whole Tumor (WT)", report.subregions.whole_tumor),
                ("Tumor Core (TC)", report.subregions.tumor_core),
                ("Enhancing Tumor (ET)", report.subregions.enhancing_tumor),
            ]:
                if sub:
                    rows.append({
                        "metric": label,
                        "value": f"{sub.value} {sub.unit}" if sub.value is not None else "Missing",
                        "status": sub.status,
                    })
        if rows:
            blocks.append(
                RichContentBlock(
                    type=RichBlockType.MEASUREMENT_TABLE,
                    title="Segmentation Measurements",
                    data={"rows": rows},
                )
            )

        # Uncertainty notice if applicable
        if report.missing_fields or (
            report.segmentation_metrics and report.segmentation_metrics.uncertainty_notes
        ):
            blocks.append(
                RichContentBlock(
                    type=RichBlockType.UNCERTAINTY_NOTICE,
                    title="Uncertainty & Missing Data Notice",
                    data={
                        "missing_fields": report.missing_fields,
                        "uncertainty_score": (
                            report.segmentation_metrics.uncertainty_score
                            if report.segmentation_metrics
                            else None
                        ),
                        "notes": (
                            report.segmentation_metrics.uncertainty_notes
                            if report.segmentation_metrics
                            else None
                        ),
                    },
                )
            )
        return blocks

    @staticmethod
    def _describe_region_function(region_name: str) -> str:
        low = region_name.lower()
        if "frontal" in low or "precentral" in low:
            return "executive function, planning, voluntary movement, and speech production"
        if "temporal" in low or "hippocamp" in low or "amygdala" in low:
            return "auditory processing, language comprehension, and memory formation"
        if "parietal" in low or "postcentral" in low:
            return "sensory perception, spatial awareness, and visuomotor coordination"
        if "occipital" in low or "calcarine" in low or "lingual" in low:
            return "visual processing and visual-spatial interpretation"
        if "insula" in low:
            return "interoception, autonomic regulation, pain perception, and speech-motor integration"
        if "thalamus" in low:
            return "relaying sensory and motor signals to the cerebral cortex and regulating alertness"
        if "caudate" in low or "putamen" in low or "pallidum" in low or "accumbens" in low:
            return "motor control, procedural learning, and movement coordination"
        if "cerebell" in low:
            return "balance, posture, and fine motor coordination"
        if "brainstem" in low or "pons" in low or "medulla" in low:
            return "vital autonomic functions such as breathing, heart rate, and cranial nerve pathways"
        if "ventricle" in low:
            return "cerebrospinal fluid (CSF) circulation and cushioning"
        return "regional neural processing and white-matter connectivity"

    def answer_direct_lookup(
        self, question: str, report: PatientReport, language: str = "en"
    ) -> Tuple[str, List[str]]:
        """Deterministically answer direct report lookup questions without cloud AI."""
        q = question.lower()
        lang = language if language in ("en", "kn", "ta", "te") else "en"
        uncertainty_flags: List[str] = []

        if any(k in q for k in ("patient name", "who is the patient", "client name")):
            name = report.patient_name or "Not recorded in this report"
            age_str = f", Age: {report.patient_age}" if report.patient_age is not None else ", Age: not recorded"
            return (
                f"**Patient Name:** {name}{age_str}\n"
                f"**Report ID:** `{report.report_id}` (`{report.provenance_label}`)",
                uncertainty_flags,
            )

        if any(k in q for k in ("patient age", "how old")):
            if report.patient_age is not None:
                return f"**Patient Age:** {report.patient_age} years (Report `{report.report_id}`).", uncertainty_flags
            uncertainty_flags.append("patient_age is missing from this report.")
            return (
                f"The patient's age is **not recorded** in report `{report.report_id}`.",
                uncertainty_flags,
            )

        if any(k in q for k in ("report id", "case id", "analysis date", "when was the mri")):
            return (
                f"- **Case ID:** `{report.case_id}`\n"
                f"- **Report ID:** `{report.report_id}`\n"
                f"- **Analysis Date:** {report.analysis_date or 'Not recorded'}\n"
                f"- **Modality:** {report.modality}\n"
                f"- **Provenance:** `{report.provenance_label}`",
                uncertainty_flags,
            )

        # Specific single-subregion volume queries (WT / TC / ET)
        if any(k in q for k in ("wt", "whole tumor")) and "volume" in q and "tc" not in q and "et" not in q:
            wt = report.subregions.whole_tumor if report.subregions else None
            if wt and wt.value is not None:
                if lang == "kn":
                    return f"ನಿಮ್ಮ MRI ವಿಶ್ಲೇಷಣೆ (`{report.report_id}`) ಪ್ರಕಾರ, **Whole Tumor (WT)** ಗಾತ್ರವು **{wt.value} {wt.unit}** ಆಗಿದೆ.", uncertainty_flags
                if lang == "ta":
                    return f"உங்கள் MRI பகுப்பாய்வின் (`{report.report_id}`) படி, **Whole Tumor (WT)** அளவு **{wt.value} {wt.unit}** ஆகும்.", uncertainty_flags
                if lang == "te":
                    return f"మీ MRI విశ్లేషణ (`{report.report_id}`) ప్రకారం, **Whole Tumor (WT)** పరిమాణం **{wt.value} {wt.unit}**.", uncertainty_flags
                return f"According to your MRI analysis (`{report.report_id}`), your **Whole Tumor (WT)** volume is **{wt.value} {wt.unit}**.", uncertainty_flags
            uncertainty_flags.append("whole_tumor missing")
            return f"Whole Tumor (WT) volume is **not available** in report `{report.report_id}`.", uncertainty_flags

        if any(k in q for k in ("tc", "tumor core")) and "volume" in q and "wt" not in q and "et" not in q:
            tc = report.subregions.tumor_core if report.subregions else None
            if tc and tc.value is not None:
                return f"According to your MRI analysis (`{report.report_id}`), your **Tumor Core (TC)** volume is **{tc.value} {tc.unit}**.", uncertainty_flags
            uncertainty_flags.append("tumor_core missing")
            return f"Tumor Core (TC) volume is **not available** in report `{report.report_id}`.", uncertainty_flags

        if any(k in q for k in ("et", "enhancing tumor")) and "volume" in q and "wt" not in q and "tc" not in q:
            et = report.subregions.enhancing_tumor if report.subregions else None
            if et and et.value is not None:
                return f"According to your MRI analysis (`{report.report_id}`), your **Enhancing Tumor (ET)** volume is **{et.value} {et.unit}**.", uncertainty_flags
            uncertainty_flags.append("enhancing_tumor missing")
            return f"Enhancing Tumor (ET) volume is **not available** in report `{report.report_id}`.", uncertainty_flags

        if any(k in q for k in ("dimension", "length", "width", "height")) and "volume" not in q:
            if report.tumor_dimensions:
                d = report.tumor_dimensions
                l_s = f"{d.length_mm} {d.unit}" if d.length_mm is not None else "Missing"
                w_s = f"{d.width_mm} {d.unit}" if d.width_mm is not None else "Missing"
                h_s = f"{d.height_mm} {d.unit}" if d.height_mm is not None else "Missing"
                if d.height_mm is None or d.length_mm is None or d.width_mm is None:
                    uncertainty_flags.append("partial tumor_dimensions")
                return f"According to your MRI analysis (`{report.report_id}`), the bounding dimensions (L × W × H) are **{l_s} × {w_s} × {h_s}**.", uncertainty_flags
            uncertainty_flags.append("tumor_dimensions missing")
            return f"Tumor dimensions are **not available** in report `{report.report_id}`.", uncertainty_flags

        if any(k in q for k in ("volume", "size", "dimension", "length", "width", "height")):
            lines = [f"Here are the verified measurements from report `{report.report_id}`:"]
            if report.total_tumor_volume and report.total_tumor_volume.value is not None:
                lines.append(
                    f"- **Total Tumor Volume:** {report.total_tumor_volume.value} {report.total_tumor_volume.unit}"
                )
            else:
                lines.append("- **Total Tumor Volume:** Not available in this report.")
                uncertainty_flags.append("total_tumor_volume missing")

            if report.tumor_dimensions:
                d = report.tumor_dimensions
                l_s = f"{d.length_mm} {d.unit}" if d.length_mm is not None else "Missing"
                w_s = f"{d.width_mm} {d.unit}" if d.width_mm is not None else "Missing"
                h_s = f"{d.height_mm} {d.unit}" if d.height_mm is not None else "Missing"
                lines.append(f"- **Bounding Dimensions (L × W × H):** {l_s} × {w_s} × {h_s}")
                if d.height_mm is None or d.length_mm is None or d.width_mm is None:
                    uncertainty_flags.append("partial tumor_dimensions")

            if report.subregions:
                for label, sub in [
                    ("Whole Tumor (WT)", report.subregions.whole_tumor),
                    ("Tumor Core (TC)", report.subregions.tumor_core),
                    ("Enhancing Tumor (ET)", report.subregions.enhancing_tumor),
                ]:
                    if sub and sub.value is not None:
                        lines.append(f"- **{label}:** {sub.value} {sub.unit}")
                    else:
                        lines.append(f"- **{label}:** Missing / not quantified in this report.")
                        uncertainty_flags.append(f"{label} missing")

            lines.append(
                "\n*Note: These measurements are generated by an automated segmentation model and "
                "should be reviewed by a qualified radiologist or physician.*"
            )
            return "\n".join(lines), uncertainty_flags

        if any(k in q for k in ("where is the tumor", "where is my tumor", "anatomical location", "which brain", "which region", "affected region", "which side", "hemisphere", "overlap", "function")):
            loc = report.anatomical_localization
            if not loc or loc.status != "available" or (not loc.primary_location and not loc.affected_regions):
                uncertainty_flags.append("anatomical_localization missing")
                return (
                    f"Anatomical localization details are currently unavailable or unreliable for report `{report.report_id}`. "
                    "No anatomical regions are invented when atlas registration is unavailable.",
                    uncertainty_flags,
                )

            loc_meta: Dict[str, Any] = {}
            raw_meta = (report.metadata or {}).get("localization_details_json")
            if raw_meta:
                try:
                    loc_meta = json.loads(raw_meta)
                except Exception:
                    loc_meta = {}

            regions_detail = loc_meta.get("regions") or []
            hemi = loc.hemisphere or loc_meta.get("hemisphere") or "Not specified"
            if "which side" in q or ("hemisphere" in q and "region" not in q):
                return (
                    f"According to your MRI anatomical localization (`{report.report_id}`), the affected hemisphere is **{hemi}** "
                    f"(primary region: **{loc.primary_location}**).",
                    uncertainty_flags,
                )

            if "function" in q:
                target_names = loc.affected_regions[:5] or ([loc.primary_location] if loc.primary_location else [])
                lines = [f"General physiological functions of the overlapping brain regions in report `{report.report_id}`:"]
                for rname in target_names:
                    lines.append(f"- **{rname}:** Typically involved in {self._describe_region_function(rname)}.")
                lines.append(
                    "\n*Important:* Anatomical overlap on MRI indicates spatial proximity, **not** a confirmed loss of function. "
                    "Actual neurological symptoms depend on many factors and must be evaluated by a clinician."
                )
                return "\n".join(lines), uncertainty_flags

            if regions_detail:
                lines = [
                    f"According to your MRI anatomical localization (`{report.report_id}`):",
                    f"- **Affected Hemisphere:** {hemi}",
                    f"- **Highest Tumor Overlap (WT):** **{loc.primary_location}**",
                ]
                if loc_meta.get("tc_primary") or loc_meta.get("et_primary"):
                    lines.append(
                        f"- **Compartment Primary Regions:** TC: {loc_meta.get('tc_primary') or 'N/A'} | ET: {loc_meta.get('et_primary') or 'N/A'}"
                    )
                lines.append("- **Overlapping Anatomical Regions:**")
                for rg in regions_detail[:6]:
                    rname = rg.get("region_name", "Unknown")
                    ov_cm3 = rg.get("overlap_cm3")
                    ov_pct = rg.get("tumor_overlap_pct")
                    metrics_str = f" — {ov_cm3} cm³ ({ov_pct}% of tumor)" if ov_cm3 is not None and ov_pct is not None else ""
                    lines.append(f"  - **{rname}**{metrics_str} *(general role: {self._describe_region_function(rname)})*")
                lines.append(
                    "\n*Note: Anatomical overlap indicates spatial proximity on MRI and does not by itself confirm clinical functional impairment.*"
                )
                return "\n".join(lines), uncertainty_flags

            regions = ", ".join(loc.affected_regions) if loc.affected_regions else (loc.primary_location or "None listed")
            return (
                f"According to your MRI analysis (`{report.report_id}`), the segmented tumor is primarily located in **{loc.primary_location}** "
                f"({hemi}). Affected regions: **{regions}**.\n\n"
                "*Note: Anatomical overlap indicates spatial proximity on MRI and does not confirm functional impairment.*",
                uncertainty_flags,
            )

        # Fallback to structured summary
        return (
            f"**Report Summary (`{report.report_id}`):** {report.existing_summary or 'No pre-generated summary available.'}",
            uncertainty_flags,
        )
