"""Public A4 multipage PDF generator for the Privacy & Clinical Security policy."""

from io import BytesIO
from fastapi import APIRouter
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

router = APIRouter(prefix="/api/security-policy", tags=["security-policy"])

NAVY = colors.HexColor("#103B5C")
MINT_BG = colors.HexColor("#E6F6F2")
MINT_HEADER = colors.HexColor("#CDEEE7")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_BORDER = colors.HexColor("#D97706")
AMBER_TEXT = colors.HexColor("#78350F")
SLATE_TEXT = colors.HexColor("#25313D")
MUTED_TEXT = colors.HexColor("#64748B")
BORDER_DARK = colors.HexColor("#111111")
BORDER_SOFT = colors.HexColor("#94A3B8")


class NumberedPolicyCanvas(canvas.Canvas):
    """Draws consistent A4 header/footer with Page X of Y numbering."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(num_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, page_count: int):
        page_width, _ = A4
        margin_x = 16 * mm
        footer_y = 11 * mm

        self.saveState()
        self.setStrokeColor(BORDER_SOFT)
        self.setLineWidth(0.5)
        self.line(margin_x, footer_y + 4 * mm, page_width - margin_x, footer_y + 4 * mm)

        self.setFont("Times-Roman", 8.5)
        self.setFillColor(MUTED_TEXT)
        self.drawString(
            margin_x,
            footer_y,
            "Neuro Resonence AI · Privacy & Clinical Security Policy (Document ID: NRAI-SEC-2026-V1.2)",
        )
        self.drawRightString(
            page_width - margin_x,
            footer_y,
            f"Page {self._pageNumber} of {page_count}",
        )
        self.restoreState()


def _build_styles():
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "PolicyKicker",
            parent=base["Normal"],
            fontName="Times-Bold",
            fontSize=8.5,
            leading=11,
            textColor=NAVY,
        ),
        "title": ParagraphStyle(
            "PolicyTitle",
            parent=base["Title"],
            fontName="Times-Bold",
            fontSize=19,
            leading=23,
            textColor=NAVY,
            alignment=0,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "PolicySubtitle",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=10.5,
            leading=14,
            textColor=SLATE_TEXT,
            spaceAfter=6,
        ),
        "meta": ParagraphStyle(
            "PolicyMeta",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=8.5,
            leading=12,
            textColor=SLATE_TEXT,
        ),
        "section_label": ParagraphStyle(
            "PolicySectionLabel",
            parent=base["Normal"],
            fontName="Times-Bold",
            fontSize=8,
            leading=10,
            textColor=NAVY,
        ),
        "section_title": ParagraphStyle(
            "PolicySectionTitle",
            parent=base["Heading2"],
            fontName="Times-Bold",
            fontSize=12,
            leading=15,
            textColor=NAVY,
            spaceBefore=0,
            spaceAfter=0,
        ),
        "subhead": ParagraphStyle(
            "PolicySubhead",
            parent=base["Heading3"],
            fontName="Times-Bold",
            fontSize=10,
            leading=13,
            textColor=NAVY,
            spaceBefore=4,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "PolicyBody",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_TEXT,
            spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "PolicyBullet",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=9.2,
            leading=13,
            leftIndent=10,
            firstLineIndent=-7,
            textColor=SLATE_TEXT,
            spaceAfter=2.5,
        ),
        "sub_bullet": ParagraphStyle(
            "PolicySubBullet",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=8.8,
            leading=12.5,
            leftIndent=20,
            firstLineIndent=-7,
            textColor=SLATE_TEXT,
            spaceAfter=2,
        ),
        "callout": ParagraphStyle(
            "PolicyCallout",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=9,
            leading=12.8,
            textColor=NAVY,
        ),
        "amber_callout": ParagraphStyle(
            "PolicyAmberCallout",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=9,
            leading=12.8,
            textColor=AMBER_TEXT,
        ),
        "table_header": ParagraphStyle(
            "PolicyTableHeader",
            parent=base["Normal"],
            fontName="Times-Bold",
            fontSize=8.5,
            leading=11,
            textColor=NAVY,
        ),
        "table_cell": ParagraphStyle(
            "PolicyTableCell",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=8.3,
            leading=11.5,
            textColor=SLATE_TEXT,
        ),
    }


def _section_banner(label: str, title: str, styles: dict, content_width: float, is_amber: bool = False):
    bg = AMBER_BG if is_amber else MINT_HEADER
    border = AMBER_BORDER if is_amber else BORDER_DARK
    t_style = styles["amber_callout"] if is_amber else styles["section_label"]
    h_style = (
        ParagraphStyle(
            "AmberSectionTitle",
            parent=styles["section_title"],
            textColor=AMBER_TEXT,
        )
        if is_amber
        else styles["section_title"]
    )
    tbl = Table(
        [[Paragraph(label.upper(), t_style)], [Paragraph(title, h_style)]],
        colWidths=[content_width],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.7, border),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (0, 0), 6),
                ("BOTTOMPADDING", (0, 0), (0, 0), 1),
                ("TOPPADDING", (0, 1), (0, 1), 1),
                ("BOTTOMPADDING", (0, 1), (0, 1), 6),
            ]
        )
    )
    return tbl


def _boxed_card(paragraphs: list, content_width: float, bg=colors.white, border=BORDER_SOFT):
    tbl = Table([[paragraphs]], colWidths=[content_width])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def generate_security_policy_pdf() -> bytes:
    """Render the complete Privacy & Clinical Security policy into an A4 PDF."""
    buffer = BytesIO()
    margin_x = 16 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=16 * mm,
        bottomMargin=19 * mm,
        title="Neuro Resonence AI - Privacy & Clinical Security Policy",
        author="Neuro Resonence AI Development Group",
    )
    content_width = A4[0] - 2 * margin_x
    styles = _build_styles()
    story = []

    # 1. Header Banner
    header_content = [
        Paragraph("CLINICAL WORKSTATION POLICY &nbsp;&nbsp;|&nbsp;&nbsp; Document ID: NRAI-SEC-2026-V1.2", styles["kicker"]),
        Paragraph("Privacy &amp; Clinical Security", styles["title"]),
        Paragraph(
            "How Neuro Resonence AI handles medical imaging data, protects access, and supports responsible clinical research.",
            styles["subtitle"],
        ),
        Paragraph(
            "<b>Last Evaluated:</b> November 2026 &nbsp;&bull;&nbsp; "
            "<b>Architecture:</b> Zero External Cloud PHI Storage &nbsp;&bull;&nbsp; "
            "<b>Protocol:</b> Multi-Parametric 3D Structural MRI (FLAIR, T1, T1ce, T2)",
            styles["meta"],
        ),
    ]
    story.append(_boxed_card(header_content, content_width, bg=MINT_BG, border=BORDER_DARK))
    story.append(Spacer(1, 5 * mm))

    # 2. Security Overview Summary Cards
    overview_cards = [
        [
            Paragraph(
                "<b>DATA SHIELD — Data Protection &amp; Sandboxing</b><br/>"
                "MRI NIfTI structural volumes (.nii.gz) are ingested and segmented within an isolated local workstation "
                "execution boundary. Voxel volumes are never shared with public generative AI endpoints.",
                styles["table_cell"],
            ),
            Paragraph(
                "<b>GOVERNANCE — Access Control &amp; Authorization</b><br/>"
                "Clinical operator sessions enforce distinct profile context between diagnostic neuroradiology review "
                "and multi-center benchmark validation models, preventing accidental dataset intermixing.",
                styles["table_cell"],
            ),
            Paragraph(
                "<b>EXECUTION — Secure Local Processing &amp; Storage</b><br/>"
                "Sliding-window UNETR deep learning inference and 3D marching cubes surface extraction execute directly "
                "on the operator's local runtime, with immediate session wiping capabilities.",
                styles["table_cell"],
            ),
        ]
    ]
    col_w = content_width / 3.0
    overview_tbl = Table(overview_cards, colWidths=[col_w, col_w, col_w])
    overview_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4FCFA")),
                ("BOX", (0, 0), (0, 0), 0.6, BORDER_SOFT),
                ("BOX", (1, 0), (1, 0), 0.6, BORDER_SOFT),
                ("BOX", (2, 0), (2, 0), 0.6, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(overview_tbl)
    story.append(Spacer(1, 6 * mm))

    # Section 1
    story.append(
        KeepTogether(
            [
                _section_banner("Section 1 · Imaging Modalities & Ingestion", "Patient Data & Medical Imaging Handling", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "Neuro Resonence AI is engineered specifically to process 3D multi-parametric Magnetic Resonance Imaging "
                    "(mpMRI) datasets. The system strictly processes structural volume files conforming to the NIfTI-1 data standard.",
                    styles["body"],
                ),
            ]
        )
    )
    story.append(Paragraph("Supported Input Sequences", styles["subhead"]))
    for item in [
        "<b>FLAIR:</b> Fluid-Attenuated Inversion Recovery (peritumoral edema delineation)",
        "<b>T1 Native:</b> Pre-contrast longitudinal relaxation (anatomical reference)",
        "<b>T1ce:</b> Gadolinium-contrast enhanced T1 (active vascularized rim)",
        "<b>T2-Weighted:</b> Transverse relaxation (hyperintense non-enhancing lesion tissue)",
    ]:
        story.append(Paragraph(f"&bull; {item}", styles["bullet"]))

    story.append(Paragraph("Runtime Processing &amp; Storage Boundaries", styles["subhead"]))
    for item in [
        "<b>Execution Host:</b> Processed strictly on the local host instance (<font face='Courier'>127.0.0.1:8000</font>).",
        "<b>Zero 3rd-Party AI Transmission:</b> Voxel matrices are never transmitted to public LLMs or external cloud vision inference providers.",
        "<b>Dedicated Runtime Storage (C:):</b> All operational runtime assets are stored on dedicated storage (<font face='Courier'>C:\\NeuroResonenceAI</font>), completely decoupled from application code (<font face='Courier'>D:</font>) and read-only verified model weights (<font face='Courier'>N:</font>). Specific backend directories comprise:",
    ]:
        story.append(Paragraph(f"&bull; {item}", styles["bullet"]))
    for sub in [
        "<b>Uploads:</b> Ingested scans in <font face='Courier'>C:\\NeuroResonenceAI\\uploads</font>",
        "<b>Outputs:</b> Segmentation masks, mesh files, and adaptive review artifacts in <font face='Courier'>C:\\NeuroResonenceAI\\outputs</font>",
        "<b>Temporary Storage:</b> Transient slice extractions and processing buffers in <font face='Courier'>C:\\NeuroResonenceAI\\temp</font>",
        "<b>Logs:</b> Structured execution and audit logs in <font face='Courier'>C:\\NeuroResonenceAI\\logs</font>",
        "<b>Backups:</b> Pre-integration snapshots and verified manifests in <font face='Courier'>C:\\NeuroResonenceAI\\backups</font>",
    ]:
        story.append(Paragraph(f"&ndash; {sub}", styles["sub_bullet"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(
        _boxed_card(
            [
                Paragraph(
                    "<b>Deletion Request:</b> Operators can immediately delete uploaded MRI sequences, predicted masks, and "
                    "temporary marching cubes meshes at any time by clearing the session using the &quot;Reset Session&quot; control "
                    "or clearing active files from the dedicated uploads (<font face='Courier'>C:\\NeuroResonenceAI\\uploads</font>) "
                    "and temporary storage (<font face='Courier'>C:\\NeuroResonenceAI\\temp</font>) directories.",
                    styles["amber_callout"],
                )
            ],
            content_width,
            bg=AMBER_BG,
            border=AMBER_BORDER,
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 2
    story.append(
        KeepTogether(
            [
                _section_banner("Section 2 · PHI Mitigation & Metadata", "Data De-identification & Protected Health Information (PHI)", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "Protection of patient privacy begins before file upload. Neuro Resonence AI is designed specifically for "
                    "de-identified research volumes:",
                    styles["body"],
                ),
            ]
        )
    )
    story.append(
        _boxed_card(
            [
                Paragraph("<b>NIfTI Format Inherent Protection</b>", styles["subhead"]),
                Paragraph(
                    "Unlike clinical DICOM images which store 18 HIPAA Safe Harbor direct identifiers (e.g., Patient Name, "
                    "Medical Record Number, Date of Birth, Treating Physician) embedded directly in image tags, NIfTI "
                    "(.nii/.nii.gz) files store only matrix geometry (voxel dimensions, spatial affine transformation, and voxel "
                    "intensity values). Direct demographic tags are absent from the NIfTI header standard.",
                    styles["body"],
                ),
            ],
            content_width,
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        _boxed_card(
            [
                Paragraph("<b>Anonymized Session Keys &amp; Filename Scrubbing</b>", styles["subhead"]),
                Paragraph(
                    "Uploaded volumes are mapped to programmatic pseudo-identifiers (e.g., "
                    "<font face='Courier'>case_anon_01017</font> or <font face='Courier'>session_20261122_XXXX</font>). "
                    "Clinical names and patient identifiers in original file paths are decoupled from analytical reporting.",
                    styles["body"],
                ),
            ],
            content_width,
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        _boxed_card(
            [
                Paragraph(
                    "<b>Crucial Clinical Notice on Craniofacial Features:</b> Raw, non-skull-stripped full-head MRI scans can "
                    "theoretically be rendered in 3D to reconstruct soft-tissue facial topography. Users must ensure that images "
                    "uploaded for clinical research have undergone defacing or skull-stripping protocols (such as standard BraTS "
                    "brain parenchyma extraction) prior to ingestion.",
                    styles["callout"],
                )
            ],
            content_width,
            bg=MINT_BG,
            border=NAVY,
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 3
    story.append(
        KeepTogether(
            [
                _section_banner("Section 3 · Technical Safeguards & Cryptography", "Encryption, Transmission & Host Safeguards", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "Neuro Resonence AI implements defense-in-depth engineering practices to protect system state and data integrity:",
                    styles["body"],
                ),
            ]
        )
    )
    for heading, desc in [
        (
            "In-Transit Network Protection",
            "Production enterprise deployments require TLS 1.3 / HTTPS encryption for all browser-to-backend traffic, "
            "preventing network packet interception or man-in-the-middle tampering of slice buffers.",
        ),
        (
            "Storage at Rest &amp; Host ACLs",
            "Runtime directories are restricted by operating system Access Control Lists (ACLs) to the authenticated "
            "application execution service account, backed by host full-disk encryption (BitLocker / dm-crypt).",
        ),
        (
            "Strict Input Verification",
            "Incoming uploads are sanitized with magic byte validation (gzip/NIfTI header verification), maximum payload "
            "constraints (500 MB limit), and tensor dimension sanity bounds (min 128³, max 512³).",
        ),
        (
            "Cross-Origin Resource Sharing (CORS)",
            "API endpoints are governed by strict CORS policies allowing only authorized frontend origins, preventing "
            "unauthorized third-party script invocations against clinical endpoints.",
        ),
    ]:
        story.append(Paragraph(f"&bull; <b>{heading}:</b> {desc}", styles["bullet"]))
    story.append(Spacer(1, 5 * mm))

    # Section 4 (RBAC Table)
    rbac_rows = [
        [
            Paragraph("Role Tier", styles["table_header"]),
            Paragraph("Persona", styles["table_header"]),
            Paragraph("Permitted Operations", styles["table_header"]),
            Paragraph("Scope Restrictions", styles["table_header"]),
        ],
        [
            Paragraph("<b>Tier 1 · Radiologist</b>", styles["table_cell"]),
            Paragraph("Senior Attending Neuroradiologist", styles["table_cell"]),
            Paragraph(
                "Full MPR Orthogonal View, 3D Mesh Inspection, Slice Annotation &amp; Contour Correction, Clinical Report PDF generation",
                styles["table_cell"],
            ),
            Paragraph("Restricted to authorized patient cohorts", styles["table_cell"]),
        ],
        [
            Paragraph("<b>Tier 2 · Researcher</b>", styles["table_cell"]),
            Paragraph("AI / Imaging Research Fellow", styles["table_cell"]),
            Paragraph(
                "Model Lab Benchmark comparison (UNETR vs Self-Distillation), Stage 1–3 continual training dynamics, Dice metric analysis",
                styles["table_cell"],
            ),
            Paragraph("Anonymized public benchmarks only", styles["table_cell"]),
        ],
        [
            Paragraph("<b>Tier 3 · Administrator</b>", styles["table_cell"]),
            Paragraph("Medical Physics / IT Specialist", styles["table_cell"]),
            Paragraph(
                "Workstation calibration, display preferences, model checkpoint reloading, runtime cache clearing",
                styles["table_cell"],
            ),
            Paragraph("Workstation system settings only", styles["table_cell"]),
        ],
    ]
    rbac_tbl = Table(
        rbac_rows,
        colWidths=[content_width * 0.19, content_width * 0.21, content_width * 0.39, content_width * 0.21],
        repeatRows=1,
    )
    rbac_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), MINT_HEADER),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_DARK),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(
        KeepTogether(
            [
                _section_banner("Section 4 · Identity & Authorization", "Role-Based Access Control (RBAC) Architecture", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "Neuro Resonence AI establishes structured operational roles for multi-disciplinary clinical environments:",
                    styles["body"],
                ),
                rbac_tbl,
                Spacer(1, 2 * mm),
                Paragraph(
                    "<b>Implementation Notice:</b> Current releases enforce client-session authorization. Integration with "
                    "institutional Single Sign-On (SSO) via SAML 2.0 / OpenID Connect (OIDC) is planned for multi-facility "
                    "enterprise deployments.",
                    styles["body"],
                ),
            ]
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 5
    story.append(
        KeepTogether(
            [
                _section_banner("Section 5 · Lifecycle & Persistence", "Data Retention, Session Lifecycle & Deletion", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph("Neuro Resonence AI adheres to a minimal persistence principle:", styles["body"]),
                Paragraph(
                    "&bull; <b>Volatile Memory Caches:</b> Slice raster caches and 3D mesh vertex buffers reside in volatile "
                    "memory (RAM) and are discarded when switching cases or closing the browser session.",
                    styles["bullet"],
                ),
                Paragraph(
                    "&bull; <b>Session Artifacts:</b> Predicted probability volumes (<font face='Courier'>probabilities.nii.gz</font>) "
                    "and extracted meshes are retained only within localized session directories to facilitate immediate review.",
                    styles["bullet"],
                ),
                Paragraph(
                    "&bull; <b>Immediate Operator Purge:</b> Clinical operators can delete all active upload sessions directly "
                    "from the workstation interface without residual orphaned temporary files.",
                    styles["bullet"],
                ),
            ]
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 6
    story.append(
        KeepTogether(
            [
                _section_banner("Section 6 · Governance Alignment", "Healthcare Standards & Regulatory Considerations", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "To support research integrity and hospital IT evaluations, the platform architecture aligns with leading "
                    "health data governance frameworks:",
                    styles["body"],
                ),
                Paragraph(
                    "&bull; <b>HIPAA Security Rule Alignment:</b> Engineered to satisfy 45 CFR Part 164 Subpart C technical "
                    "safeguards (access control § 164.312(a), audit controls § 164.312(b), data integrity § 164.312(c), and "
                    "transmission security § 164.312(e)) within institutional deployments.",
                    styles["bullet"],
                ),
                Paragraph(
                    "&bull; <b>DICOM PS 3.15 Conformance:</b> Incorporates principles from DICOM Part 15 Annex E "
                    "(Application-Level Confidentiality Profiles) for sanitizing non-anatomical header tags and spatial matrix preservation.",
                    styles["bullet"],
                ),
                Spacer(1, 1.5 * mm),
                _boxed_card(
                    [
                        Paragraph(
                            "<b>Regulatory Qualification:</b> References to HIPAA, DICOM, or ISO frameworks denote architectural "
                            "engineering alignment only. Reference to a standard does not establish independent legal certification, "
                            "third-party attestation, or FDA 510(k) pre-market medical device clearance.",
                            styles["body"],
                        )
                    ],
                    content_width,
                    bg=colors.HexColor("#F8FAFC"),
                ),
            ]
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 7
    story.append(
        KeepTogether(
            [
                _section_banner(
                    "Section 7 · Investigational Status & Disclaimer",
                    "Clinical Use, Research Limitations & Diagnostic Scope",
                    styles,
                    content_width,
                    is_amber=True,
                ),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "Neuro Resonence AI is an investigational software platform designed for clinical research, self-distillation "
                    "algorithm benchmarking, and multi-parametric visualization.",
                    styles["body"],
                ),
                Paragraph(
                    "&bull; <b>Algorithmic Predictions:</b> Segmented whole tumor (WT), tumor core (TC), and enhancing tumor (ET) "
                    "regions represent probabilistic spatial boundaries generated by deep neural networks. Predictions must be "
                    "reviewed by a board-certified neuroradiologist.",
                    styles["bullet"],
                ),
                Paragraph(
                    "&bull; <b>Histological Grading:</b> Volumetric spatial extents (cm³) do not establish histological WHO grade "
                    "(Grade 1–4) or molecular status (IDH1/2, 1p/19q codeletion, MGMT methylation), which require surgical biopsy "
                    "and laboratory neuropathology.",
                    styles["bullet"],
                ),
                Paragraph(
                    "This system is not authorized or certified as a primary standalone diagnostic medical device. It is intended "
                    "to assist medical imaging researchers, imaging scientists, and healthcare trainees under qualified professional supervision.",
                    styles["body"],
                ),
            ]
        )
    )
    story.append(Spacer(1, 5 * mm))

    # Section 8
    story.append(
        KeepTogether(
            [
                _section_banner("Section 8 · Contacts & Audit Trail", "Privacy Inquiries, Audits & Governance Contacts", styles, content_width),
                Spacer(1, 2.5 * mm),
                Paragraph(
                    "For institutional inquiries regarding security architecture, algorithmic validation protocols, or clinical "
                    "research collaboration agreements:",
                    styles["body"],
                ),
                _boxed_card(
                    [
                        Paragraph(
                            "<b>Clinical Research &amp; Governance:</b> Neuro Resonence AI Development Group — "
                            "Adaptive Self-Distillation 3D Brain Tumor Project (<font color='#1B6284'>governance@neuroresonence.internal</font>)<br/>"
                            "<b>Hospital Sandbox Security Inquiries:</b> Workstation Security Operations — "
                            "FastAPI Localhost Sandbox Runtime (<font color='#1B6284'>security@neuroresonence.internal</font>)<br/>"
                            "<b>Document Control:</b> Version 1.2 · Evaluated November 2026 · Neuro Resonence AI Healthcare Portal",
                            styles["body"],
                        )
                    ],
                    content_width,
                    bg=MINT_BG,
                    border=BORDER_SOFT,
                ),
            ]
        )
    )

    doc.build(story, canvasmaker=NumberedPolicyCanvas)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


@router.get("/pdf")
async def download_security_policy_pdf():
    """Publicly accessible endpoint returning the complete Privacy & Clinical Security PDF."""
    pdf_bytes = generate_security_policy_pdf()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="Neuro-Resonence-AI-Privacy-Clinical-Security-Policy.pdf"',
            "Cache-Control": "no-store",
        },
    )
