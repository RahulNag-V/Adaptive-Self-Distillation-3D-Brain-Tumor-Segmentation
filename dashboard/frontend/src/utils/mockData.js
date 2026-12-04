/**
 * NeuroSeg 3D - Demonstration Mock Data
 *
 * IMPORTANT SCIENTIFIC NOTICE:
 * This file contains strictly synthetic / demonstration placeholder data for UI development.
 * It is clearly separated from real inference and MUST NOT be presented as actual runtime results.
 */

import { VERIFIED_STAGE3_MODEL } from './verifiedModelStats';

export const IS_DEMO_DATA = true;

export const DEMO_CASE_METADATA = {
  patientId: "DEMO_PATIENT_01069",
  cohort: "UI Preview Fallback (No Live Backend Inference Active)",
  acquisitionDate: "2024-03-15",
  modalities: [
    { name: "FLAIR", filename: "BraTS2021_01069_flair.nii.gz", size: "2.4 MB", status: "Validated" },
    { name: "T1", filename: "BraTS2021_01069_t1.nii.gz", size: "2.2 MB", status: "Validated" },
    { name: "T1ce", filename: "BraTS2021_01069_t1ce.nii.gz", size: "2.5 MB", status: "Validated" },
    { name: "T2", filename: "BraTS2021_01069_t2.nii.gz", size: "2.3 MB", status: "Validated" }
  ],
  volumeDimensions: {
    shape: [240, 240, 155],
    voxelSpacing: [1.0, 1.0, 1.0], // mm
    unit: "mm³"
  },
  modelInfo: {
    name: VERIFIED_STAGE3_MODEL.modelName,
    architecture: "UNETR (Adaptive Self-Distillation)",
    framework: "PyTorch 2.11 + MONAI 1.6.1 • Research-Use-Only",
    checkpoint: `${VERIFIED_STAGE3_MODEL.checkpointFilename} (Stage 3, Epoch 8 • UI Preview Fallback)`,
    inputResolution: "96 × 96 × 96 (Sliding Window, overlap 0.25)",
    inferenceTime: "N/A (Run Live Scan on Upload Tab)",
  },
  // UI Preview fallback metrics (cohort reference; live case metrics appear after running inference)
  benchmarkMetrics: {
    groundTruthProvided: true,
    isCohortReference: true,
    cohortReferenceNote: "Stage 3 holdout validation cohort (n=100) reference; run live inference for patient-specific metrics",
    meanDice: 0.8130,
    wtDice: 0.8807,
    tcDice: 0.7997,
    etDice: 0.7587,
    meanHd95: 20.80,
    wtHd95: 23.50,
    tcHd95: 19.85,
    etHd95: 19.04,
    hd95Unit: "voxels",
  },
  // Preview placeholder volumes (replaced automatically by live session burden)
  volumetrics: {
    wholeTumorVolumeCm3: 42.15,
    tumorCoreVolumeCm3: 18.60,
    enhancingTumorVolumeCm3: 11.45,
    edemaVolumeCm3: 23.55,
  }
};

export const UNLABELED_SCAN_DEMO = {
  patientId: "CLINICAL_UNLABELED_SCAN_001",
  cohort: "Custom Prospective Ingestion (Unlabeled Preview)",
  modalities: [
    { name: "FLAIR", filename: "patient_scan_flair.nii.gz", size: "2.8 MB", status: "Validated" },
    { name: "T1", filename: "patient_scan_t1.nii.gz", size: "2.6 MB", status: "Validated" },
    { name: "T1ce", filename: "patient_scan_t1ce.nii.gz", size: "2.9 MB", status: "Validated" },
    { name: "T2", filename: "patient_scan_t2.nii.gz", size: "2.7 MB", status: "Validated" }
  ],
  modelInfo: {
    name: VERIFIED_STAGE3_MODEL.modelName,
    inferenceTime: "N/A",
  },
  benchmarkMetrics: {
    groundTruthProvided: false,
    meanDice: null,
    wtDice: null,
    tcDice: null,
    etDice: null,
    meanHd95: null,
    note: "Ground truth not provided. Quantitative validation metrics (Dice/HD95) are unavailable."
  },
  volumetrics: {
    wholeTumorVolumeCm3: 36.80,
    tumorCoreVolumeCm3: 14.20,
    enhancingTumorVolumeCm3: 8.90,
    edemaVolumeCm3: 22.60,
  }
};

export const REGION_LEGEND = [
  {
    code: "WT",
    name: "Whole Tumor",
    description: "Entire abnormal tissue (Edema + Necrotic Core + Enhancing Tumor)",
    color: "#EAB308", // Clinical Gold / Yellow
    hexRgb: "rgb(234, 179, 8)",
    labels: [1, 2, 3, 4]
  },
  {
    code: "TC",
    name: "Tumor Core",
    description: "Necrotic Core + Active Enhancing Tumor",
    color: "#EF4444", // Clinical Red
    hexRgb: "rgb(239, 68, 68)",
    labels: [1, 3, 4]
  },
  {
    code: "ET",
    name: "Enhancing Tumor",
    description: "Hyper-intense Gadolinium contrast-enhancing active malignancy",
    color: "#38BDF8", // Clinical Cyan / Sky Blue
    hexRgb: "rgb(56, 189, 248)",
    labels: [3, 4]
  }
];
