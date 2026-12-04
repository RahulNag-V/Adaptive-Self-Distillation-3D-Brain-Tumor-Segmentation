"""
Complete multipage A4 PDF report generator using ReportLab (in-memory BytesIO, zero temp files).
Reproduces every section of the Neuro Resonence AI Clinical Volumetric Report with:
- Automatic A4 pagination and "Page X of N" numbering
- Top-center optional hospital logo + institutional header
- Patient Information + Prepared By (self-reported profile)
- Scan & spatial metadata
- Section 1: Lesion Volumetric Compartment Quantitation + Spatial/Component metrics
- Section 2: Synchronized Multiplanar Slice Snapshots (Axial, Coronal, Sagittal PNGs)
- Section 3: Algorithmic Provenance & Verified Stage 3 Benchmark (n=100)
- Section 4: Quantitative Volumetric Interpretation, Research-Use-Only Disclaimer & Sign-Off
"""
import io
import logging
from pathlib import Path
from typing import Any, Dict, Optional
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.clinical_report_export.schemas import PatientReportDetails
from app.profile.schemas import ClinicalProfileResponse
from app.profile.service import get_hospital_logo_path
from app.services.volume_service import VolumeService

logger = logging.getLogger("neuroseg3d.report_pdf")


class NumberedCanvas(pdf_canvas.Canvas):
    """Two-pass canvas to render 'Page X of N' footers and bottom-aligned final-page sign-off."""

    def __init__(self, *args, signoff_table=None, left_margin=0.55 * inch, usable_width=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._signoff_table = signoff_table
        self._left_margin = left_margin
        self._usable_width = usable_width or (A4[0] - 2 * left_margin)

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber == num_pages and self._signoff_table is not None:
                self._draw_final_page_signoff()
            self._draw_page_footer(num_pages)
            super().showPage()
        super().save()

    def _draw_final_page_signoff(self):
        _, h = self._signoff_table.wrapOn(self, self._usable_width, 1.5 * inch)
        # Position signature block ~20mm above bottom edge, cleanly above the 10mm page footer
        self._signoff_table.drawOn(self, self._left_margin, 20 * mm)

    def _draw_page_footer(self, page_count: int):
        self.saveState()
        self.setFont("Times-Roman", 8.5)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawString(self._left_margin, 10 * mm, "Neuro Resonence AI | Research-Use-Only Clinical MRI Report")
        self.drawRightString(
            A4[0] - self._left_margin,
            10 * mm,
            f"Page {self._pageNumber} of {page_count}",
        )
        self.restoreState()


def _p_text(value: Any) -> str:
    return xml_escape(str(value or ""))


def _fmt_vol(val: Any) -> str:
    if val is None:
        return "Unavailable"
    try:
        return f"{float(val):.3f} cm3"
    except (TypeError, ValueError):
        return "Unavailable"


def _fmt_int(val: Any) -> str:
    if val is None:
        return "N/A"
    try:
        return f"{int(val):,}"
    except (TypeError, ValueError):
        return "N/A"


def _fmt_share(part: Any, total: Any) -> str:
    try:
        t = float(total)
        p = float(part)
        if t <= 0:
            return "N/A"
        return f"{(p / t) * 100:.1f}% (of WT)"
    except (TypeError, ValueError):
        return "N/A"


def _render_slice_flowable(
    patient_id: str,
    plane: str,
    index: int,
    modality: str,
    seg_source: str,
    width_in: float = 2.05,
) -> Any:
    try:
        png_bytes = VolumeService.render_slice(
            subject_id=patient_id,
            plane=plane,
            index=index,
            modality=modality,
            seg_source=seg_source,
            show_wt=True,
            show_tc=True,
            show_et=True,
            opacity=0.75,
            show_overlay=True,
        )
        if png_bytes:
            return RLImage(io.BytesIO(png_bytes), width=width_in * inch, height=width_in * inch, kind="proportional")
    except Exception as exc:
        logger.debug("Slice render skipped for %s %s: %s", patient_id, plane, exc)
    return Paragraph("<i>Slice preview unavailable</i>", getSampleStyleSheet()["Normal"])


def generate_clinical_report_pdf_bytes(
    patient_id: str,
    seg_source: str,
    burden_data: Dict[str, Any],
    profile: ClinicalProfileResponse,
    patient_details: PatientReportDetails,
    generated_at_iso: str,
    modality: str = "flair",
    localization_data: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Generates the complete multipage A4 clinical MRI analysis report PDF strictly in memory."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.52 * inch,
        bottomMargin=0.62 * inch,
        title="Neuro Resonence AI - Clinical MRI Analysis Report",
        author=profile.display_name or profile.full_name,
    )

    usable_w = A4[0] - (1.10 * inch)
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#103B5C")
    teal = colors.HexColor("#0F766E")
    slate = colors.HexColor("#475569")
    border_col = colors.HexColor("#98D9CE")
    dark_border = colors.HexColor("#111111")
    bg_soft = colors.HexColor("#F8FCFB")
    bg_mint = colors.HexColor("#EBF8F6")

    inst_style = ParagraphStyle(
        "InstitutionHeader", parent=styles["Heading1"], fontName="Times-Bold",
        fontSize=15, leading=18, alignment=TA_CENTER, textColor=navy, spaceAfter=2,
    )
    loc_style = ParagraphStyle(
        "InstitutionLoc", parent=styles["Normal"], fontName="Times-Roman",
        fontSize=10, leading=13, alignment=TA_CENTER, textColor=slate, spaceAfter=6,
    )
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Heading2"], fontName="Times-Bold",
        fontSize=13, leading=16, alignment=TA_CENTER, textColor=colors.black, spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "ReportSub", parent=styles["Normal"], fontName="Times-Italic",
        fontSize=9.5, leading=12, alignment=TA_CENTER, textColor=teal, spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading3"], fontName="Times-Bold",
        fontSize=10.5, leading=13, textColor=navy, spaceBefore=8, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BodyTimes", parent=styles["Normal"], fontName="Times-Roman",
        fontSize=9, leading=12.5, textColor=colors.black,
    )
    small_style = ParagraphStyle(
        "SmallTimes", parent=styles["Normal"], fontName="Times-Roman",
        fontSize=8.5, leading=11.5, textColor=slate,
    )

    story = []

    # --- TOP CENTER INSTITUTIONAL HEADER ---
    if profile.has_hospital_logo:
        logo_path = get_hospital_logo_path(profile.user_id)
        if logo_path.exists():
            rl_logo = RLImage(str(logo_path), width=0.6 * inch, height=0.6 * inch, kind="proportional")
            rl_logo.hAlign = "CENTER"
            story.append(rl_logo)
            story.append(Spacer(1, 3))

    story.append(Paragraph(_p_text(profile.institution_name), inst_style))
    story.append(Paragraph(_p_text(profile.institution_location), loc_style))
    story.append(Paragraph("Clinical MRI Analysis Report", title_style))
    story.append(Paragraph("Powered by Neuro Resonence AI", sub_style))

    # --- DOCUMENT & APPLICATION PROVENANCE BAR ---
    nrai_logo_path = Path(__file__).resolve().parents[3] / "frontend" / "public" / "nrai-logo.png"
    left_cell = (
        RLImage(str(nrai_logo_path), width=0.42 * inch, height=0.42 * inch, kind="proportional")
        if nrai_logo_path.exists()
        else Paragraph("<b>Neuro Resonence AI</b>", body_style)
    )
    prov_table = Table(
        [[
            left_cell,
            Paragraph(
                "<b>Neuro Resonence AI — Research Workstation</b><br/>"
                "Department of Radiological AI &amp; Neuro-Oncology Computing",
                body_style,
            ),
            Paragraph(
                f"<b>Document:</b> NRAI-QUANT-REPORT<br/>"
                f"<b>Generated:</b> {_p_text(generated_at_iso)}<br/>"
                f"<b>Model:</b> neuro_resonence_final.pth (stage3-epoch8)",
                small_style,
            ),
        ]],
        colWidths=[0.55 * inch, usable_w * 0.52, usable_w - (0.55 * inch) - (usable_w * 0.52)],
    )
    prov_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.75, dark_border),
        ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(prov_table)
    story.append(Spacer(1, 8))

    # --- PATIENT INFORMATION & PREPARED BY ---
    prep_lines = [
        f"<b>Full Name:</b> {_p_text(profile.display_name or profile.full_name)}",
        f"<b>Designation:</b> {_p_text(profile.designation)}",
        f"<b>Specialization:</b> {_p_text(profile.specialization)}",
    ]
    if profile.department:
        prep_lines.append(f"<b>Department:</b> {_p_text(profile.department)}")
    if profile.qualifications:
        prep_lines.append(f"<b>Qualifications:</b> {_p_text(profile.qualifications)} (Self-Reported)")
    if profile.medical_registration_number:
        prep_lines.append(f"<b>Reg. No. (Self-Reported):</b> {_p_text(profile.medical_registration_number)}")
    prep_lines.append(f"<b>Institution:</b> {_p_text(profile.institution_name)}")

    meta_table = Table(
        [
            [
                Paragraph("<b>PATIENT INFORMATION</b>", body_style),
                Paragraph("<b>PREPARED BY (SELF-REPORTED PROFILE)</b>", body_style),
            ],
            [
                Paragraph(
                    f"<b>Patient Name:</b> {_p_text(patient_details.patient_name)}<br/>"
                    f"<b>Age:</b> {_p_text(patient_details.patient_age)} years<br/>"
                    f"<b>Gender:</b> {_p_text(patient_details.patient_gender)}<br/>"
                    f"<b>Case / Subject ID:</b> {_p_text(patient_id)}<br/>"
                    f"<b>Report Date &amp; Time:</b> {_p_text(generated_at_iso)}",
                    body_style,
                ),
                Paragraph("<br/>".join(prep_lines), body_style),
            ],
        ],
        colWidths=[usable_w * 0.48, usable_w * 0.52],
    )
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), bg_mint),
        ("BOX", (0, 0), (-1, -1), 0.75, dark_border),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # --- SCAN & SPATIAL METADATA ---
    dims = burden_data.get("dimensions") or burden_data.get("volume_dimensions") or [240, 240, 155]
    src_label = burden_data.get("assessment_source_label") or (
        "AI Prediction Mask" if seg_source == "prediction" else "Ground Truth Annotation"
    )
    scan_table = Table(
        [[
            Paragraph(f"<b>Subject / Case ID</b><br/>{_p_text(patient_id)}", body_style),
            Paragraph(f"<b>Voxel Dimensions</b><br/>{dims[0]} x {dims[1]} x {dims[2]}", body_style),
            Paragraph("<b>Spatial Resolution</b><br/>1.0 x 1.0 x 1.0 mm3 Iso", body_style),
            Paragraph(f"<b>Assessment Source</b><br/>{_p_text(src_label)}", body_style),
        ]],
        colWidths=[usable_w * 0.25] * 4,
    )
    scan_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
        ("BOX", (0, 0), (-1, -1), 0.75, border_col),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(scan_table)
    story.append(Spacer(1, 6))

    # --- SECTION 1: LESION VOLUMETRIC COMPARTMENT QUANTITATION ---
    wt = burden_data.get("whole_tumor") or {}
    tc = burden_data.get("tumor_core") or {}
    et = burden_data.get("enhancing_tumor") or {}
    sub = burden_data.get("subcomponents") or {}
    ed = sub.get("edema") or {}
    nc = sub.get("necrotic_core") or {}
    rel_pct = (burden_data.get("relative_tumor_burden") or {}).get("relative_burden_percentage")
    burden_cat = (burden_data.get("burden_category") or {}).get("label", "N/A")
    peak_info = wt.get("maximum_cross_sectional_area") or {}
    peak_axial = int(peak_info.get("peak_axial_slice_index") or (dims[2] // 2))
    total_cc = burden_data.get("total_connected_components")

    vol_rows = [
        ["Anatomical Region", "Volume (cm3)", "Voxel Count", "Intracranial / WT Share", "Clinical Description"],
        [
            "Whole Tumor (WT)",
            _fmt_vol(wt.get("volume_cm3")),
            _fmt_int(wt.get("voxel_count")),
            f"{float(rel_pct):.2f}% ICB" if rel_pct is not None else "N/A",
            f"Combined edema, core & necrotic (Labels 1,2,3); Burden: {_p_text(burden_cat)}",
        ],
        [
            "Tumor Core (TC)",
            _fmt_vol(tc.get("volume_cm3")),
            _fmt_int(tc.get("voxel_count")),
            _fmt_share(tc.get("volume_cm3"), wt.get("volume_cm3")),
            "Necrotic / non-enhancing core + active enhancing tissue (Labels 1,3)",
        ],
        [
            "Enhancing Tumor (ET)",
            _fmt_vol(et.get("volume_cm3")),
            _fmt_int(et.get("voxel_count")),
            _fmt_share(et.get("volume_cm3"), wt.get("volume_cm3")),
            "Active gadolinium-enhancing hyperintense angiogenic rim (Label 3)",
        ],
        [
            "Peritumoral Edema (ED)",
            _fmt_vol(ed.get("volume_cm3")),
            _fmt_int(ed.get("voxel_count")),
            _fmt_share(ed.get("volume_cm3"), wt.get("volume_cm3")),
            "Vasogenic edema infiltrating adjacent brain parenchyma (Label 2)",
        ],
        [
            "Necrotic Core (NC)",
            _fmt_vol(nc.get("volume_cm3")),
            _fmt_int(nc.get("voxel_count")),
            _fmt_share(nc.get("volume_cm3"), wt.get("volume_cm3")),
            "Non-enhancing necrotic core (Label 1)",
        ],
    ]
    vol_table_data = [
        [Paragraph(f"<b>{c}</b>", small_style) for c in vol_rows[0]]
    ] + [
        [Paragraph(_p_text(c), small_style) for c in row] for row in vol_rows[1:]
    ]
    vol_table = Table(
        vol_table_data,
        colWidths=[usable_w * 0.19, usable_w * 0.14, usable_w * 0.13, usable_w * 0.17, usable_w * 0.37],
        repeatRows=1,
    )
    vol_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), bg_mint),
        ("BOX", (0, 0), (-1, -1), 0.75, dark_border),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_soft]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    spatial_note = Paragraph(
        f"<b>Peak Axial Slice:</b> Z = {peak_axial} | "
        f"<b>Connected Regions:</b> {_p_text(total_cc if total_cc is not None else 'N/A')} | "
        f"<b>Scale:</b> 1.0 mm3 voxel = 0.001 cm3",
        small_style,
    )
    story.append(KeepTogether([
        Paragraph("1. Lesion Volumetric Compartment Quantitation", section_style),
        vol_table,
        Spacer(1, 4),
        spatial_note,
    ]))

    # --- SECTION 2: SYNCHRONIZED MULTIPLANAR SLICE SNAPSHOTS ---
    coronal_idx = int((dims[1] or 240) // 2)
    sagittal_idx = int((dims[0] or 240) // 2)
    slice_w = (usable_w - 16) / 3.0
    img_in = (slice_w / inch) - 0.12

    slices_table = Table(
        [
            [
                Paragraph(f"<b>Axial (Z: {peak_axial})</b> — Peak Area", small_style),
                Paragraph(f"<b>Coronal (Y: {coronal_idx})</b> — Ventricles", small_style),
                Paragraph(f"<b>Sagittal (X: {sagittal_idx})</b> — Mid-Hemisphere", small_style),
            ],
            [
                _render_slice_flowable(patient_id, "axial", peak_axial, modality, seg_source, img_in),
                _render_slice_flowable(patient_id, "coronal", coronal_idx, modality, seg_source, img_in),
                _render_slice_flowable(patient_id, "sagittal", sagittal_idx, modality, seg_source, img_in),
            ],
        ],
        colWidths=[slice_w, slice_w, slice_w],
    )
    slices_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), bg_soft),
        ("BACKGROUND", (0, 1), (-1, 1), colors.black),
        ("ALIGN", (0, 1), (-1, 1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.75, dark_border),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(KeepTogether([
        Paragraph(
            f"2. Synchronized Multiplanar Slice Snapshots ({_p_text(modality.upper())} | {_p_text(src_label)})",
            section_style,
        ),
        slices_table,
    ]))

    # --- SECTION 3: ALGORITHMIC PROVENANCE & VERIFIED STAGE 3 BENCHMARK ---
    prov_bench_table = Table(
        [[
            Paragraph(
                "<b>Inference Engine Specifications</b><br/>"
                "Architecture: <b>UNETR 3D (102.2M / 102,240,836)</b><br/>"
                "Methodology: <b>Adaptive Self-Distillation (stage3-epoch8)</b><br/>"
                "Checkpoint: <b>neuro_resonence_final.pth (390.10 MiB)</b><br/>"
                "Sliding Window: <b>96 x 96 x 96 (4 ch, overlap 0.25)</b>",
                small_style,
            ),
            Paragraph(
                "<b>Stage 3 Holdout Validation Benchmark (n = 100)</b><br/>"
                "Mean Dice: <b>81.30%</b> | Median Patient Dice: <b>89.61%</b><br/>"
                "Whole Tumor (WT) Dice: <b>88.07%</b><br/>"
                "Tumor Core (TC) Dice: <b>79.97%</b> | Enhancing (ET) Dice: <b>75.87%</b><br/>"
                "Finite-only Mean HD95: <b>20.80 voxels</b> (1,141 trained / 1,251 archive)",
                small_style,
            ),
        ]],
        colWidths=[usable_w * 0.5, usable_w * 0.5],
    )
    prov_bench_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
        ("BOX", (0, 0), (-1, -1), 0.75, border_col),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(KeepTogether([
        Paragraph("3. Algorithmic Provenance &amp; Verified Stage 3 Benchmark", section_style),
        prov_bench_table,
    ]))

    # --- OPTIONAL SECTION: TUMOR ANATOMICAL LOCALIZATION ANALYSIS ---
    if (
        localization_data
        and localization_data.get("success")
        and localization_data.get("reliable")
        and localization_data.get("has_tumor")
    ):
        wt_loc = (localization_data.get("compartments") or {}).get("wt") or {}
        atlas_meta = localization_data.get("atlas") or {}
        reg_meta = localization_data.get("registration") or {}
        loc_regions = (wt_loc.get("regions") or [])[:8]

        loc_summary = Table(
            [[
                Paragraph(
                    f"<b>Primary Anatomical Region:</b> {_p_text(wt_loc.get('primary_region') or 'Unmapped')}<br/>"
                    f"<b>Hemisphere Involvement:</b> {_p_text(wt_loc.get('hemisphere_involvement') or 'N/A')}",
                    small_style,
                ),
                Paragraph(
                    f"<b>Atlas:</b> {_p_text(atlas_meta.get('atlas_version') or 'Harvard-Oxford 2mm')}<br/>"
                    f"<b>Registration Quality:</b> {_p_text(reg_meta.get('quality_status') or 'N/A')} "
                    f"(Brain Mask Dice: {reg_meta.get('brain_mask_dice', 'N/A')})",
                    small_style,
                ),
            ]],
            colWidths=[usable_w * 0.5, usable_w * 0.5],
        )
        loc_summary.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
            ("BOX", (0, 0), (-1, -1), 0.75, border_col),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))

        loc_rows = [[
            Paragraph("<b>Anatomical Region (WT)</b>", small_style),
            Paragraph("<b>Hemisphere</b>", small_style),
            Paragraph("<b>Overlap (cm<super>3</super>)</b>", small_style),
            Paragraph("<b>Tumor Overlap (%)</b>", small_style),
        ]]
        for reg_item in loc_regions:
            loc_rows.append([
                Paragraph(_p_text(reg_item.get("region_name")), small_style),
                Paragraph(_p_text(reg_item.get("hemisphere")), small_style),
                Paragraph(f"{float(reg_item.get('overlap_cm3', 0.0)):.3f}", small_style),
                Paragraph(f"{float(reg_item.get('tumor_overlap_pct', 0.0)):.2f}%", small_style),
            ])

        loc_table = Table(
            loc_rows,
            colWidths=[usable_w * 0.44, usable_w * 0.20, usable_w * 0.18, usable_w * 0.18],
            repeatRows=1,
        )
        loc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), bg_mint),
            ("BOX", (0, 0), (-1, -1), 0.75, border_col),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))

        loc_disclaimer = Paragraph(
            "<i>Anatomical localization is estimated using atlas-based image registration and AI-generated segmentation. "
            "Results are intended for research and educational purposes and require qualified professional review.</i>",
            small_style,
        )

        story.append(KeepTogether([
            Paragraph("Tumor Anatomical Localization Analysis", section_style),
            loc_summary,
            Spacer(1, 5),
            loc_table,
            Spacer(1, 4),
            loc_disclaimer,
            Spacer(1, 8),
        ]))

    # --- SECTION 4: QUANTITATIVE VOLUMETRIC INTERPRETATION, DISCLAIMER & SIGN-OFF ---
    interp_text = (burden_data.get("clinical_interpretation") or {}).get("summary") or (
        f"Quantitative volumetric analysis completed for {_p_text(patient_id)} using {_p_text(src_label)}."
    )
    interp_box = Table(
        [[Paragraph(f"<b>Quantitative Volumetric Interpretation</b><br/>{_p_text(interp_text)}", body_style)]],
        colWidths=[usable_w],
    )
    interp_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
        ("BOX", (0, 0), (-1, -1), 0.75, border_col),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))

    disclaimer_box = Table(
        [[Paragraph(
            "<b>RESEARCH-USE-ONLY DISCLAIMER:</b> This quantitative volumetric report was generated by Neuro Resonence AI "
            "(Adaptive Self-Distillation UNETR, Stage 3 Epoch 8; 1,141 directly trained [1,151 dev cohort] / 100 holdout val). "
            "Validation Dice measures segmentation overlap and is NOT diagnostic accuracy; independent external testing has not been completed, "
            "and this output requires qualified clinical review rather than standalone diagnostic use. Prepared-by details are self-reported.",
            small_style,
        )]],
        colWidths=[usable_w],
    )
    disclaimer_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_mint),
        ("BOX", (0, 0), (-1, -1), 0.75, border_col),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))

    signoff_table = Table(
        [[
            Paragraph(
                "<b>Evaluating Researcher / Clinician</b><br/><br/>"
                "______________________________________<br/>"
                "Signature &amp; Affiliation (Self-Reported)",
                small_style,
            ),
            Paragraph(
                "<b>Verification Date &amp; Institutional Seal</b><br/><br/>"
                "______________________________________<br/>"
                "Neuro Resonence AI Verification Unit",
                small_style,
            ),
        ]],
        colWidths=[usable_w * 0.5, usable_w * 0.5],
    )
    signoff_table.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.75, border_col),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    # Reserve ~27mm at the end of flowables so final page always has room for the bottom sign-off
    # without overlapping Disclaimer; if insufficient space, Spacer pushes to an extra final page.
    story.append(KeepTogether([
        Paragraph("4. Clinical Summary &amp; Governance Disclaimer", section_style),
        interp_box,
        Spacer(1, 6),
        disclaimer_box,
        Spacer(1, 1.05 * inch),
    ]))

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: NumberedCanvas(
            *args,
            signoff_table=signoff_table,
            left_margin=0.55 * inch,
            usable_width=usable_w,
            **kwargs,
        ),
    )
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes
