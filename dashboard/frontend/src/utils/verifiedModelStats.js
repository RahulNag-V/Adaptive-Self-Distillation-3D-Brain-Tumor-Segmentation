/**
 * Canonical verified metadata & holdout validation benchmarks for Neuro Resonence AI
 * Stage 3 Epoch 8 (Adaptive Self-Distillation UNETR).
 *
 * Strictly grounded in:
 * - N:\NeuroResonence_Training\NeuroResonence_Deployment_Package\deployment_manifest.json
 * - N:\NeuroResonence_Training\NeuroResonence_Deployment_Package\reports\stage1_summary.json
 * - N:\NeuroResonence_Training\NeuroResonence_Deployment_Package\reports\stage2_summary.json
 * - N:\NeuroResonence_Training\NeuroResonence_Deployment_Package\reports\stage3_summary.json
 * - N:\NeuroResonence_Training\NeuroResonence_Deployment_Package\reports\final_comparison.json
 * - N:\NeuroResonence_Training\results\verified_evaluation\20261124_203924\stage3_patient_metrics.csv
 * - Backend API (/api/health, /api/ready, /api/adaptive/catalog, /api/models/comparison, /api/analytics/history)
 */

export const VERIFIED_STAGE3_MODEL = {
  modelId: 'unetr-adaptive-stage3-ep8',
  modelName: 'Adaptive Self-Distillation UNETR (Stage 3, Epoch 8)',
  shortLabel: 'Adaptive UNETR (Stage 3, Ep 8)',
  version: 'stage3-epoch8',
  architecture: 'UNETR',
  methodology: 'Adaptive Self-Distillation',
  selectedStage: 3,
  selectedEpoch: 8,
  additionalTrainingEpochs: 30,
  checkpointFilename: 'neuro_resonence_final.pth',
  checkpointKey: 'student_state_dict',
  checkpointSha256: '9a2dc6b87b2d1b7532796eae341e3b2c237da47123c0f752db86aeecfd1d012a',
  stateTensors: 194,
  stateElements: 102240836,
  stateElementsFormatted: '102.2M (102,240,836)',
  modelSizeMiB: 390.10,
  inputModalities: ['FLAIR', 'T1', 'T1ce', 'T2'],
  inputChannels: 4,
  outputClasses: 4,
  roiSize: [96, 96, 96],
  swBatchSize: 1,
  overlap: 0.25,
  directlyTrainedPatients: 1141, // 40 pilot train + 400 Stage 1 + 400 Stage 2 + 301 Stage 3
  developmentCohortPatients: 1151, // 1,141 directly trained + 10 pilot validation
  uniqueTrainingPatients: 1141, // Verified directly trained unique patients
  validationPatients: 100, // Zero-overlap holdout validation
  totalUniquePatients: 1251, // Total unique archive subjects (1,151 dev pool + 100 holdout)
  researchUseOnly: true,
  independentTestCompleted: false,
  regulatoryNotice:
    'Research-Use-Only (Not FDA/CE Cleared). Validation Dice measures segmentation overlap and is not diagnostic accuracy; independent external test evaluation has not been completed.',
};

export const VERIFIED_STAGE3_PROGRESSION = {
  stage1: {
    stage: 'Stage 1',
    checkpoint: 'checkpoints/stages/stage1_best.pth',
    validationPatients: 100,
    meanDice: 0.7581,
    wtDice: 0.8383,
    tcDice: 0.7205,
    etDice: 0.7154,
    wtDiceTargetPresent: 0.8383,
    tcDiceTargetPresent: 0.7278,
    etDiceTargetPresent: 0.7375,
    meanHd95FiniteVoxels: 37.20,
    wtHd95FiniteVoxels: 35.25,
    tcHd95FiniteVoxels: 40.75,
    etHd95FiniteVoxels: 35.59,
    undefinedHd95Regions: 4,
    totalRegionEvaluations: 300,
    durationMinutes: 4.26,
  },
  stage2: {
    stage: 'Stage 2',
    checkpoint: 'checkpoints/stages/stage2_best.pth',
    validationPatients: 100,
    meanDice: 0.7934,
    wtDice: 0.8605,
    tcDice: 0.7773,
    etDice: 0.7425,
    wtDiceTargetPresent: 0.8605,
    tcDiceTargetPresent: 0.7852,
    etDiceTargetPresent: 0.7655,
    meanHd95FiniteVoxels: 26.07,
    wtHd95FiniteVoxels: 30.86,
    tcHd95FiniteVoxels: 26.79,
    etHd95FiniteVoxels: 20.57,
    undefinedHd95Regions: 4,
    totalRegionEvaluations: 300,
    durationMinutes: 4.03,
  },
  stage3: {
    stage: 'Stage 3 (Epoch 8 Selected)',
    checkpoint: 'neuro_resonence_final.pth',
    validationPatients: 100,
    meanDice: 0.8130,
    medianPatientDice: 0.8961,
    highestPatientDice: 0.9786,
    lowestPatientDice: 0.1704,
    wtDice: 0.8807,
    tcDice: 0.7997,
    etDice: 0.7587,
    wtDiceTargetPresent: 0.8807,
    tcDiceTargetPresent: 0.8077,
    etDiceTargetPresent: 0.7822,
    meanHd95FiniteVoxels: 20.80,
    wtHd95FiniteVoxels: 23.50,
    tcHd95FiniteVoxels: 19.85,
    etHd95FiniteVoxels: 19.04,
    undefinedHd95Regions: 4,
    tcUndefinedHd95Count: 1,
    etUndefinedHd95Count: 3,
    totalRegionEvaluations: 300,
    durationMinutes: 3.97,
  },
};

export const VERIFIED_STAGE3_DISTRIBUTION = [
  { bucket: '90–100%', count: 47, range: '>= 0.90 Mean Dice' },
  { bucket: '80–90%', count: 24, range: '0.80 – 0.90 Mean Dice' },
  { bucket: '70–80%', count: 7, range: '0.70 – 0.80 Mean Dice' },
  { bucket: '50–70%', count: 13, range: '0.50 – 0.70 Mean Dice' },
  { bucket: '< 50%', count: 9, range: '< 0.50 Mean Dice' },
];

/**
 * Single-case telemetry recorded during Stage 3 GPU verification (NOT a cohort benchmark).
 */
export const SINGLE_CASE_RTX_A1000_OBSERVATION = {
  patientId: 'BraTS2021_01069',
  gpu: 'NVIDIA RTX A1000 Laptop GPU (6 GB VRAM)',
  meanDice: 0.9677,
  wtDice: 0.9609,
  tcDice: 0.9788,
  etDice: 0.9634,
  meanHd95Voxels: 1.1381,
  endToEndSeconds: 4.028,
  forwardPassSeconds: 0.963,
  peakVramMiB: 979.76,
  note: 'Single-case GPU verification observation (not a cohort benchmark).',
};

export function isModelUnavailableError(errOrMessage, httpStatus = null) {
  const msg = String(
    typeof errOrMessage === 'string'
      ? errOrMessage
      : errOrMessage?.message || errOrMessage?.error || ''
  ).toLowerCase();

  return (
    httpStatus === 503 ||
    errOrMessage?.status === 503 ||
    msg.includes('model_unavailable') ||
    msg.includes('checkpoint') ||
    msg.includes('usb') ||
    msg.includes('sha-256') ||
    msg.includes('sha256') ||
    msg.includes('not loaded') ||
    msg.includes('drive n:') ||
    msg.includes('cannot connect to neuro resonence ai backend')
  );
}

export function formatHd95Value(value, unit = 'voxels', decimals = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return { text: 'Undefined', hasValue: false, unit: '' };
  }
  return {
    text: Number(value).toFixed(decimals),
    hasValue: true,
    unit,
  };
}
