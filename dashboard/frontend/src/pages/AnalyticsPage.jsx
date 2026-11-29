import React, { useState, useEffect, useMemo } from 'react';
import {
  Activity,
  TrendingUp,
  TrendingDown,
  Layers,
  Clock,
  Cpu,
  Download,
  CheckCircle2,
  Database,
  ShieldAlert,
  ChevronDown,
  BarChart2,
  Info,
  Minimize2,
} from 'lucide-react';
import { fetchTrainingAnalytics, fetchModelComparison } from '../api/benchmarks';
import { checkHealth, checkReady } from '../api/segmentation';
import PeakChart from '../components/ui/peak-chart';
import {
  TRAINING_OVERVIEW_METRICS,
  DATASET_RELEASE_CARDS,
  STAGE_CONTINUAL_DATA,
  STAGE1_TO_STAGE3_IMPROVEMENT,
  PATIENT_LEVEL_STAGE3_DISTRIBUTION,
  TUMOR_REGION_STAGE3_CARDS,
  TECHNICAL_SPECIFICATIONS_GROUPS,
  CHECKPOINT_OPTIMIZATION_DATA,
  SCIENTIFIC_LIMITATIONS_ITEMS,
} from '../utils/trainingDynamicsData';

// Fallback historical 10-epoch pilot Adaptive training & validation logs
const FALLBACK_PILOT_TRAINING = [
  { epoch: 1, segmentation_loss: 1.0663, online_tokenizer_loss: 0.2750, dense_predictor_loss: 0.5361, mod_loss: 0.8111, total_loss: 1.8774, lambda_ot_after: 1.2878, lambda_dp_after: 1.0989, lr: 0.0001, training_time_seconds: 33.02 },
  { epoch: 2, segmentation_loss: 1.0070, online_tokenizer_loss: 0.2109, dense_predictor_loss: 0.5514, mod_loss: 0.8776, total_loss: 1.8846, lambda_ot_after: 1.5538, lambda_dp_after: 1.1863, lr: 0.0001, training_time_seconds: 33.84 },
  { epoch: 3, segmentation_loss: 0.9694, online_tokenizer_loss: 0.0520, dense_predictor_loss: 0.5295, mod_loss: 0.7090, total_loss: 1.6784, lambda_ot_after: 1.8241, lambda_dp_after: 1.2635, lr: 0.0001, training_time_seconds: 36.51 },
  { epoch: 4, segmentation_loss: 0.9527, online_tokenizer_loss: 0.0495, dense_predictor_loss: 0.5392, mod_loss: 0.7715, total_loss: 1.7242, lambda_ot_after: 2.0000, lambda_dp_after: 1.3310, lr: 0.0001, training_time_seconds: 36.55 },
  { epoch: 5, segmentation_loss: 0.9328, online_tokenizer_loss: 0.0524, dense_predictor_loss: 0.5364, mod_loss: 0.8188, total_loss: 1.7515, lambda_ot_after: 2.0000, lambda_dp_after: 1.3899, lr: 0.0001, training_time_seconds: 35.60 },
  { epoch: 6, segmentation_loss: 0.9209, online_tokenizer_loss: 0.0488, dense_predictor_loss: 0.5360, mod_loss: 0.8427, total_loss: 1.7636, lambda_ot_after: 2.0000, lambda_dp_after: 1.4408, lr: 0.0001, training_time_seconds: 36.10 },
  { epoch: 7, segmentation_loss: 0.9018, online_tokenizer_loss: 0.0499, dense_predictor_loss: 0.5266, mod_loss: 0.8584, total_loss: 1.7601, lambda_ot_after: 2.0000, lambda_dp_after: 1.4848, lr: 0.0001, training_time_seconds: 40.34 },
  { epoch: 8, segmentation_loss: 0.8959, online_tokenizer_loss: 0.0462, dense_predictor_loss: 0.5306, mod_loss: 0.8803, total_loss: 1.7763, lambda_ot_after: 2.0000, lambda_dp_after: 1.5225, lr: 0.0001, training_time_seconds: 37.79 },
  { epoch: 9, segmentation_loss: 0.8820, online_tokenizer_loss: 0.0484, dense_predictor_loss: 0.5141, mod_loss: 0.8794, total_loss: 1.7614, lambda_ot_after: 2.0000, lambda_dp_after: 1.5550, lr: 0.0001, training_time_seconds: 37.21 },
  { epoch: 10, segmentation_loss: 0.8660, online_tokenizer_loss: 0.0525, dense_predictor_loss: 0.5435, mod_loss: 0.9501, total_loss: 1.8162, lambda_ot_after: 2.0000, lambda_dp_after: 1.5817, lr: 0.0001, training_time_seconds: 37.10 },
];

const FALLBACK_PILOT_VALIDATION = [
  { epoch: 1, WT_Dice: 0.1640, TC_Dice: 0.2177, ET_Dice: 0.2377, Mean_Dice: 0.2065, WT_HD95: 89.8592, TC_HD95: 93.9099, ET_HD95: 93.9242, Mean_HD95: 92.5644 },
  { epoch: 2, WT_Dice: 0.2081, TC_Dice: 0.3705, ET_Dice: 0.3983, Mean_Dice: 0.3256, WT_HD95: 84.1404, TC_HD95: 94.6419, ET_HD95: 94.6541, Mean_HD95: 91.1455 },
  { epoch: 3, WT_Dice: 0.2518, TC_Dice: 0.4402, ET_Dice: 0.4527, Mean_Dice: 0.3816, WT_HD95: 82.2564, TC_HD95: 93.9673, ET_HD95: 93.9950, Mean_HD95: 90.0729 },
  { epoch: 4, WT_Dice: 0.2997, TC_Dice: 0.4776, ET_Dice: 0.5172, Mean_Dice: 0.4315, WT_HD95: 77.8219, TC_HD95: 93.5184, ET_HD95: 93.5413, Mean_HD95: 88.2939 },
  { epoch: 5, WT_Dice: 0.3445, TC_Dice: 0.5293, ET_Dice: 0.5675, Mean_Dice: 0.4804, WT_HD95: 77.1162, TC_HD95: 92.6158, ET_HD95: 92.7497, Mean_HD95: 87.4939 },
  { epoch: 6, WT_Dice: 0.3950, TC_Dice: 0.5818, ET_Dice: 0.6240, Mean_Dice: 0.5336, WT_HD95: 77.2293, TC_HD95: 90.2201, ET_HD95: 90.6299, Mean_HD95: 86.0264 },
  { epoch: 7, WT_Dice: 0.4146, TC_Dice: 0.5848, ET_Dice: 0.6041, Mean_Dice: 0.5345, WT_HD95: 77.6895, TC_HD95: 89.5562, ET_HD95: 90.2686, Mean_HD95: 85.8381 },
  { epoch: 8, WT_Dice: 0.4626, TC_Dice: 0.6230, ET_Dice: 0.6321, Mean_Dice: 0.5726, WT_HD95: 76.8182, TC_HD95: 86.8596, ET_HD95: 87.6691, Mean_HD95: 83.7823 },
  { epoch: 9, WT_Dice: 0.5065, TC_Dice: 0.6692, ET_Dice: 0.6844, Mean_Dice: 0.6200, WT_HD95: 76.1740, TC_HD95: 83.6934, ET_HD95: 85.1652, Mean_HD95: 81.6775 },
  { epoch: 10, WT_Dice: 0.5139, TC_Dice: 0.6690, ET_Dice: 0.6808, Mean_Dice: 0.6212, WT_HD95: 74.9400, TC_HD95: 82.4485, ET_HD95: 83.9547, Mean_HD95: 80.4477 },
];

const FALLBACK_BASELINE_TRAINING = [
  { epoch: 1, total_loss: 1.0558, segmentation_loss: 1.0558, auxiliary_loss: 0.0, val_loss: 0.9889 },
  { epoch: 2, total_loss: 0.9840, segmentation_loss: 0.9840, auxiliary_loss: 0.0, val_loss: 0.9189 },
  { epoch: 3, total_loss: 0.9392, segmentation_loss: 0.9392, auxiliary_loss: 0.0, val_loss: 0.9074 },
  { epoch: 4, total_loss: 0.9210, segmentation_loss: 0.9210, auxiliary_loss: 0.0, val_loss: 0.8829 },
  { epoch: 5, total_loss: 0.8977, segmentation_loss: 0.8977, auxiliary_loss: 0.0, val_loss: 0.8433 },
  { epoch: 6, total_loss: 0.8722, segmentation_loss: 0.8722, auxiliary_loss: 0.0, val_loss: 0.8196 },
  { epoch: 7, total_loss: 0.8498, segmentation_loss: 0.8498, auxiliary_loss: 0.0, val_loss: 0.7948 },
  { epoch: 8, total_loss: 0.8391, segmentation_loss: 0.8391, auxiliary_loss: 0.0, val_loss: 0.7775 },
  { epoch: 9, total_loss: 0.8143, segmentation_loss: 0.8143, auxiliary_loss: 0.0, val_loss: 0.7553 },
  { epoch: 10, total_loss: 0.7869, segmentation_loss: 0.7869, auxiliary_loss: 0.0, val_loss: 0.7636 },
];

const SVG_WIDTH = 760;
const SVG_HEIGHT = 280;
const CHART_PADDING = { top: 32, right: 45, bottom: 42, left: 58 };

function buildSeriesPoints(rows, accessor, yMin, yMax) {
  const plotWidth = SVG_WIDTH - CHART_PADDING.left - CHART_PADDING.right;
  const plotHeight = SVG_HEIGHT - CHART_PADDING.top - CHART_PADDING.bottom;
  return rows.map((row, idx) => {
    const x = CHART_PADDING.left + (idx / Math.max(1, rows.length - 1)) * plotWidth;
    const raw = accessor(row);
    const val = raw === null || raw === undefined || Number.isNaN(Number(raw)) ? null : Number(raw);
    if (val === null) return null;
    const clamped = Math.max(yMin, Math.min(yMax, val));
    const normY = (clamped - yMin) / (yMax - yMin || 1);
    const y = SVG_HEIGHT - CHART_PADDING.bottom - normY * plotHeight;
    return { x, y, val, label: row.label };
  }).filter(Boolean);
}

export default function AnalyticsPage({ onNavigate }) {
  // Backend live API state (with verified fallbacks if backend unavailable)
  const [pilotTraining, setPilotTraining] = useState(FALLBACK_PILOT_TRAINING);
  const [pilotValidation, setPilotValidation] = useState(FALLBACK_PILOT_VALIDATION);
  const [baselineTraining, setBaselineTraining] = useState(FALLBACK_BASELINE_TRAINING);
  const [stagedApiReports, setStagedApiReports] = useState(null);
  const [verifiedStatsApi, setVerifiedStatsApi] = useState(null);
  const [healthState, setHealthState] = useState(null);
  const [readyState, setReadyState] = useState(null);
  const [apiSyncStatus, setApiSyncStatus] = useState('syncing'); // 'syncing' | 'live' | 'fallback'

  // Section 5: Expandable training stages (independent disclosure)
  const [openStages, setOpenStages] = useState({ stage1: false, stage2: false, stage3: true });

  // Section 6: Interactive chart controls
  const [activeChartTab, setActiveChartTab] = useState('dice'); // 'dice' | 'hd95' | 'loss' | 'adaptive'
  const [stageScope, setStageScope] = useState('all_stages'); // 'all_stages' | 'stage1' | 'stage2' | 'stage3' | 'pilot'
  const [lossSourceScope, setLossSourceScope] = useState('all_stages'); // 'all_stages' | 'stage1' | 'stage2' | 'stage3' | 'pilot_adaptive' | 'pilot_baseline'
  const [diceSeriesVisible, setDiceSeriesVisible] = useState({ mean: true, wt: true, tc: true, et: true });
  const [lossSeriesVisible, setLossSeriesVisible] = useState({
    total: true,
    seg: true,
    ot: true,
    dp: false,
    mod: true,
    val: true,
  });
  const [adaptiveSeriesVisible, setAdaptiveSeriesVisible] = useState({ ot: true, dp: true, lr: false });

  const [selectedPointIndex, setSelectedPointIndex] = useState(27); // Default: Stage 3 Ep 8 (index 27 of 30)
  const [hoveredPointIndex, setHoveredPointIndex] = useState(null);

  // Section 10: Technical specifications accordion
  const [specsOpen, setSpecsOpen] = useState(false);

  // Live API loading using existing endpoints only
  useEffect(() => {
    let active = true;
    async function loadAllTelemetry() {
      try {
        const [histRes, compRes, healthRes, readyRes] = await Promise.all([
          fetchTrainingAnalytics().catch(() => null),
          fetchModelComparison().catch(() => null),
          checkHealth().catch(() => null),
          checkReady().catch(() => null),
        ]);
        if (!active) return;

        if (histRes) {
          if (histRes.adaptive_training?.length) {
            setPilotTraining(
              histRes.adaptive_training.map((r) => ({
                epoch: r.epoch,
                segmentation_loss: Number(r.segmentation_loss) || 0,
                online_tokenizer_loss: Number(r.online_tokenizer_loss) || 0,
                dense_predictor_loss: Number(r.dense_predictor_loss) || 0,
                mod_loss: Number(r.mod_loss) || 0,
                total_loss: Number(r.total_loss) || 0,
                lambda_ot_after: Number(r.lambda_ot_after ?? r.lambda_ot) || 1.0,
                lambda_dp_after: Number(r.lambda_dp_after ?? r.lambda_dp) || 1.0,
                lr: 0.0001,
                training_time_seconds: Number(r.training_time_seconds) || 0,
              }))
            );
          }
          if (histRes.adaptive_validation?.length) {
            setPilotValidation(
              histRes.adaptive_validation.map((r) => ({
                epoch: r.epoch,
                WT_Dice: Number(r.WT_Dice) || 0,
                TC_Dice: Number(r.TC_Dice) || 0,
                ET_Dice: Number(r.ET_Dice) || 0,
                Mean_Dice: Number(r.Mean_Dice) || 0,
                WT_HD95: Number(r.WT_HD95) || 0,
                TC_HD95: Number(r.TC_HD95) || 0,
                ET_HD95: Number(r.ET_HD95) || 0,
                Mean_HD95: Number(r.Mean_HD95) || 0,
              }))
            );
          }
          if (histRes.baseline_training?.length) {
            setBaselineTraining(histRes.baseline_training);
          }
          if (histRes.staged_curriculum) {
            setStagedApiReports(histRes.staged_curriculum);
          }
        }
        if (compRes?.active_model_verified_stats) {
          setVerifiedStatsApi(compRes.active_model_verified_stats);
        }
        if (compRes?.staged_curriculum_reports?.reports && !histRes?.staged_curriculum) {
          setStagedApiReports(compRes.staged_curriculum_reports.reports);
        }
        if (healthRes) setHealthState(healthRes);
        if (readyRes) setReadyState(readyRes);
        setApiSyncStatus(histRes || compRes ? 'live' : 'fallback');
      } catch {
        if (active) setApiSyncStatus('fallback');
      }
    }
    loadAllTelemetry();
    return () => {
      active = false;
    };
  }, []);

  // Merge live API stage metrics with canonical stage metadata
  const stageCards = useMemo(() => {
    return ['stage1', 'stage2', 'stage3'].map((k) => {
      const base = STAGE_CONTINUAL_DATA[k];
      const apiStage = stagedApiReports?.[k];
      return {
        ...base,
        finalMetrics: {
          meanDice: apiStage?.mean_dice ?? base.finalMetrics.meanDice,
          wtDice: apiStage?.WT_dice ?? base.finalMetrics.wtDice,
          tcDice: apiStage?.TC_dice ?? base.finalMetrics.tcDice,
          etDice: apiStage?.ET_dice ?? base.finalMetrics.etDice,
          finiteHd95Voxels: apiStage?.mean_hd95_finite_only ?? base.finalMetrics.finiteHd95Voxels,
          wtHd95FiniteVoxels: apiStage?.WT_hd95_finite_mean ?? base.finalMetrics.wtHd95FiniteVoxels,
          tcHd95FiniteVoxels: apiStage?.TC_hd95_finite_mean ?? base.finalMetrics.tcHd95FiniteVoxels,
          etHd95FiniteVoxels: apiStage?.ET_hd95_finite_mean ?? base.finalMetrics.etHd95FiniteVoxels,
          undefinedHd95Regions: apiStage?.undefined_hd95_regions ?? base.finalMetrics.undefinedHd95Regions,
        },
      };
    });
  }, [stagedApiReports]);

  // Live overview values backed by /api/models/comparison + /api/health
  const overviewValues = useMemo(() => {
    const vm = verifiedStatsApi?.validation_metrics;
    const s3 = stageCards[2]?.finalMetrics;
    return {
      ...TRAINING_OVERVIEW_METRICS,
      uniqueTrainingPatients: 1141,
      developmentCohortPatients: verifiedStatsApi?.unique_training_patients ?? 1151,
      validationPatients: verifiedStatsApi?.validation_patients ?? TRAINING_OVERVIEW_METRICS.validationPatients,
      finalMeanDicePct: ((vm?.mean_dice ?? s3?.meanDice ?? 0.8130) * 100).toFixed(2),
      medianPatientDicePct: ((vm?.median_patient_dice ?? 0.8961) * 100).toFixed(2),
      finalFiniteHd95Voxels: (vm?.mean_hd95_finite_only_voxels ?? s3?.finiteHd95Voxels ?? 20.80).toFixed(2),
      selectedCheckpoint:
        healthState?.version === 'stage3-epoch8' || verifiedStatsApi?.selected_epoch === 8
          ? 'Stage 3, Epoch 8'
          : TRAINING_OVERVIEW_METRICS.selectedCheckpoint,
      backendOnline: healthState?.status === 'ok' && readyState?.checkpoint_available !== false,
      modelUnavailable: healthState?.status === 'model_unavailable' || readyState?.checkpoint_available === false,
    };
  }, [verifiedStatsApi, stageCards, healthState, readyState]);

  // Continual 30-epoch combined series + per-stage series
  const continualValRows = useMemo(() => {
    const mapStage = (stageObj, stageShort) =>
      stageObj.validationHistory.map((r) => ({
        ...r,
        stageKey: stageObj.key,
        stageLabel: `${stageObj.title} Ep ${r.epoch}`,
        label: `${stageShort}·${r.epoch}`,
        isBestEpoch: r.epoch === stageObj.bestCheckpointEpoch,
      }));
    return [
      ...mapStage(STAGE_CONTINUAL_DATA.stage1, 'S1'),
      ...mapStage(STAGE_CONTINUAL_DATA.stage2, 'S2'),
      ...mapStage(STAGE_CONTINUAL_DATA.stage3, 'S3'),
    ];
  }, []);

  const continualTrainRows = useMemo(() => {
    const mapStage = (stageObj, stageShort) =>
      stageObj.trainingHistory.map((r) => ({
        ...r,
        stageKey: stageObj.key,
        stageLabel: `${stageObj.title} Ep ${r.epoch}`,
        label: `${stageShort}·${r.epoch}`,
        isBestEpoch: r.epoch === stageObj.bestCheckpointEpoch,
      }));
    return [
      ...mapStage(STAGE_CONTINUAL_DATA.stage1, 'S1'),
      ...mapStage(STAGE_CONTINUAL_DATA.stage2, 'S2'),
      ...mapStage(STAGE_CONTINUAL_DATA.stage3, 'S3'),
    ];
  }, []);

  // Resolve chart rows & series per activeChartTab & stageScope
  const chartModel = useMemo(() => {
    // 1. Dice Progression (Tab A) & HD95 Progression (Tab B)
    if (activeChartTab === 'dice' || activeChartTab === 'hd95') {
      let rows = continualValRows;
      let peakIdx = 27; // Stage 3 Ep 8 inside 30 points
      if (stageScope === 'stage1') {
        rows = STAGE_CONTINUAL_DATA.stage1.validationHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 1 Ep ${r.epoch}`, isBestEpoch: r.epoch === 9 }));
        peakIdx = 8;
      } else if (stageScope === 'stage2') {
        rows = STAGE_CONTINUAL_DATA.stage2.validationHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 2 Ep ${r.epoch}`, isBestEpoch: r.epoch === 8 }));
        peakIdx = 7;
      } else if (stageScope === 'stage3') {
        rows = STAGE_CONTINUAL_DATA.stage3.validationHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 3 Ep ${r.epoch}`, isBestEpoch: r.epoch === 8 }));
        peakIdx = 7;
      } else if (stageScope === 'pilot') {
        rows = pilotValidation.map((r) => ({ ...r, label: `P·${r.epoch}`, stageLabel: `Pilot Ep ${r.epoch}`, isBestEpoch: r.epoch === 10 }));
        peakIdx = 9;
      }

      if (activeChartTab === 'dice') {
        const yMin = stageScope === 'pilot' ? 0.10 : 0.45;
        const yMax = stageScope === 'pilot' ? 0.80 : 0.95;
        const yAxisLabels =
          stageScope === 'pilot'
            ? ['80%', '62.5%', '45%', '27.5%', '10%']
            : ['95%', '82.5%', '70%', '57.5%', '45%'];
        const defs = [
          diceSeriesVisible.mean && { id: 'mean', label: 'Mean Dice', shortLabel: 'Mean', color: '#103B5C', strokeWidth: 3, isArea: true, acc: (d) => d.Mean_Dice },
          diceSeriesVisible.wt && { id: 'wt', label: 'Whole Tumor (WT)', shortLabel: 'WT', color: '#B45309', strokeWidth: 2, isArea: false, acc: (d) => d.WT_Dice },
          diceSeriesVisible.tc && { id: 'tc', label: 'Tumor Core (TC)', shortLabel: 'TC', color: '#DC2626', strokeWidth: 2, isArea: false, acc: (d) => d.TC_Dice },
          diceSeriesVisible.et && { id: 'et', label: 'Enhancing Tumor (ET)', shortLabel: 'ET', color: '#0891B2', strokeWidth: 2, isArea: false, acc: (d) => d.ET_Dice },
        ].filter(Boolean);
        const series = defs.map((s) => ({
          ...s,
          points: buildSeriesPoints(rows, s.acc, yMin, yMax),
        }));
        const peakPt = series[0]?.points?.[peakIdx]
          ? { ...series[0].points[peakIdx], label: 'Best', val: rows[peakIdx]?.Mean_Dice }
          : null;
        return {
          rows,
          series,
          yAxisLabels,
          xAxisLabels: rows.map((r) => r.label),
          unit: '%',
          formatValue: (v) => (v * 100).toFixed(2),
          peakPoint: peakPt,
          defaultIdx: peakIdx,
        };
      }

      // Tab B: Historical epoch-wise HD95
      const yMin = stageScope === 'pilot' ? 70 : 10;
      const yMax = stageScope === 'pilot' ? 100 : 80;
      const hdUnit = stageScope === 'pilot' ? 'mm' : 'vox (ep log)';
      const yAxisLabels =
        stageScope === 'pilot'
          ? ['100 mm', '92.5 mm', '85 mm', '77.5 mm', '70 mm']
          : ['80', '62.5', '45', '27.5', '10'];
      const hdDefs = [
        { id: 'mean_hd95', label: 'Recorded Epoch Mean HD95', shortLabel: 'Mean HD95', color: '#DC2626', strokeWidth: 3, isArea: true, acc: (d) => d.Mean_HD95 },
        { id: 'wt_hd95', label: 'WT Recorded HD95', shortLabel: 'WT', color: '#B45309', strokeWidth: 1.75, dash: '4 3', isArea: false, acc: (d) => d.WT_HD95 },
        { id: 'tc_hd95', label: 'TC Recorded HD95', shortLabel: 'TC', color: '#103B5C', strokeWidth: 1.75, dash: '2 2', isArea: false, acc: (d) => d.TC_HD95 },
        { id: 'et_hd95', label: 'ET Recorded HD95', shortLabel: 'ET', color: '#0891B2', strokeWidth: 1.75, isArea: false, acc: (d) => d.ET_HD95 },
      ];
      const series = hdDefs.map((s) => ({
        ...s,
        points: buildSeriesPoints(rows, s.acc, yMin, yMax),
      }));
      return {
        rows,
        series,
        yAxisLabels,
        xAxisLabels: rows.map((r) => r.label),
        unit: hdUnit,
        formatValue: (v) => v.toFixed(2),
        peakPoint: series[0]?.points?.[peakIdx] || null,
        defaultIdx: peakIdx,
      };
    }

    // 2. Training Loss Progression (Tab C) & Adaptive Dynamics (Tab D)
    let tRows = continualTrainRows;
    let peakIdx = 27;
    if (lossSourceScope === 'stage1') {
      tRows = STAGE_CONTINUAL_DATA.stage1.trainingHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 1 Ep ${r.epoch}`, isBestEpoch: r.epoch === 9 }));
      peakIdx = 8;
    } else if (lossSourceScope === 'stage2') {
      tRows = STAGE_CONTINUAL_DATA.stage2.trainingHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 2 Ep ${r.epoch}`, isBestEpoch: r.epoch === 8 }));
      peakIdx = 7;
    } else if (lossSourceScope === 'stage3') {
      tRows = STAGE_CONTINUAL_DATA.stage3.trainingHistory.map((r) => ({ ...r, label: `E${r.epoch}`, stageLabel: `Stage 3 Ep ${r.epoch}`, isBestEpoch: r.epoch === 8 }));
      peakIdx = 7;
    } else if (lossSourceScope === 'pilot_adaptive') {
      tRows = pilotTraining.map((r) => ({ ...r, label: `P·${r.epoch}`, stageLabel: `Pilot Adaptive Ep ${r.epoch}`, isBestEpoch: r.epoch === 10 }));
      peakIdx = 9;
    } else if (lossSourceScope === 'pilot_baseline') {
      tRows = baselineTraining.map((r) => ({
        epoch: r.epoch,
        label: `B·${r.epoch}`,
        stageLabel: `Pilot Baseline Ep ${r.epoch}`,
        total_loss: r.total_loss,
        segmentation_loss: r.segmentation_loss,
        online_tokenizer_loss: null,
        dense_predictor_loss: null,
        mod_loss: r.auxiliary_loss,
        val_loss: r.val_loss,
        lambda_ot_after: null,
        lambda_dp_after: null,
        lr: 0.0001,
        isBestEpoch: r.epoch === 10,
      }));
      peakIdx = 9;
    }

    if (activeChartTab === 'loss') {
      const yMin = 0.0;
      const yMax = lossSourceScope === 'pilot_adaptive' ? 2.0 : 1.5;
      const yAxisLabels =
        lossSourceScope === 'pilot_adaptive'
          ? ['2.00', '1.50', '1.00', '0.50', '0.00']
          : ['1.50', '1.125', '0.75', '0.375', '0.00'];
      const defs = [
        lossSeriesVisible.total && { id: 'total', label: 'Total Loss', shortLabel: 'Total', color: '#103B5C', strokeWidth: 2.75, isArea: true, acc: (d) => d.total_loss },
        lossSeriesVisible.seg && { id: 'seg', label: 'Segmentation Loss', shortLabel: 'Seg', color: '#399DBA', strokeWidth: 2.25, isArea: false, acc: (d) => d.segmentation_loss },
        lossSeriesVisible.ot && lossSourceScope !== 'pilot_baseline' && { id: 'ot', label: 'Online Tokenizer Loss', shortLabel: 'OT', color: '#059669', strokeWidth: 2, isArea: false, acc: (d) => d.online_tokenizer_loss },
        lossSeriesVisible.dp && lossSourceScope !== 'pilot_baseline' && { id: 'dp', label: 'Dense Predictor Loss', shortLabel: 'DP', color: '#7C3AED', strokeWidth: 2, dash: '4 3', isArea: false, acc: (d) => d.dense_predictor_loss },
        lossSeriesVisible.mod && { id: 'mod', label: 'MOD / Auxiliary Loss', shortLabel: 'MOD', color: '#B45309', strokeWidth: 2, dash: '2 2', isArea: false, acc: (d) => d.mod_loss },
        lossSeriesVisible.val && lossSourceScope === 'pilot_baseline' && { id: 'val', label: 'Validation Loss (Baseline)', shortLabel: 'Val Loss', color: '#DC2626', strokeWidth: 2.25, isArea: false, acc: (d) => d.val_loss },
      ].filter(Boolean);
      const series = defs
        .map((s) => ({ ...s, points: buildSeriesPoints(tRows, s.acc, yMin, yMax) }))
        .filter((s) => s.points.length >= 2);
      return {
        rows: tRows,
        series,
        yAxisLabels,
        xAxisLabels: tRows.map((r) => r.label),
        unit: '',
        formatValue: (v) => v.toFixed(4),
        peakPoint: null,
        defaultIdx: peakIdx,
      };
    }

    // Tab D: Adaptive Lambda & LR Dynamics
    const adaptiveRows = lossSourceScope === 'pilot_baseline' ? continualTrainRows : tRows;
    const isLrOnly = !adaptiveSeriesVisible.ot && !adaptiveSeriesVisible.dp && adaptiveSeriesVisible.lr;
    const yMin = isLrOnly ? 0.0 : 0.5;
    const yMax = isLrOnly ? 0.00012 : 2.2;
    const yAxisLabels = isLrOnly
      ? ['1.2e-4', '9.0e-5', '6.0e-5', '3.0e-5', '0.0']
      : ['2.20', '1.78', '1.35', '0.93', '0.50'];
    const aDefs = [
      adaptiveSeriesVisible.ot && { id: 'lot', label: 'Adaptive λ_ot (Token Alignment Weight)', shortLabel: 'λ_ot', color: '#103B5C', strokeWidth: 2.75, isArea: true, acc: (d) => d.lambda_ot_after },
      adaptiveSeriesVisible.dp && { id: 'ldp', label: 'Adaptive λ_dp (Dense Predictor Weight)', shortLabel: 'λ_dp', color: '#399DBA', strokeWidth: 2.5, dash: '4 2', isArea: false, acc: (d) => d.lambda_dp_after },
      adaptiveSeriesVisible.lr && isLrOnly && { id: 'lr', label: 'Stage Configured Learning Rate', shortLabel: 'LR', color: '#059669', strokeWidth: 2.25, isArea: false, acc: (d) => d.lr },
    ].filter(Boolean);
    const series = aDefs
      .map((s) => ({ ...s, points: buildSeriesPoints(adaptiveRows, s.acc, yMin, yMax) }))
      .filter((s) => s.points.length >= 2);
    const bestIdx =
      lossSourceScope === 'stage1' ? 8 : lossSourceScope === 'stage2' || lossSourceScope === 'stage3' ? 7 : lossSourceScope === 'pilot_adaptive' ? 9 : 27;
    return {
      rows: adaptiveRows,
      series,
      yAxisLabels,
      xAxisLabels: adaptiveRows.map((r) => r.label),
      unit: '',
      formatValue: (v) => (v < 0.01 ? v.toExponential(1) : v.toFixed(4)),
      peakPoint: series[0]?.points?.[bestIdx] || null,
      defaultIdx: bestIdx,
    };
  }, [
    activeChartTab,
    stageScope,
    lossSourceScope,
    diceSeriesVisible,
    lossSeriesVisible,
    adaptiveSeriesVisible,
    continualValRows,
    continualTrainRows,
    pilotValidation,
    pilotTraining,
    baselineTraining,
  ]);

  // Keep selectedPointIndex within active rows when tab/scope changes
  useEffect(() => {
    setHoveredPointIndex(null);
    setSelectedPointIndex(chartModel.defaultIdx ?? 0);
  }, [activeChartTab, stageScope, lossSourceScope, chartModel.defaultIdx]);

  const safeIdx = Math.min(Math.max(0, hoveredPointIndex ?? selectedPointIndex), Math.max(0, chartModel.rows.length - 1));
  const activeRow = chartModel.rows[safeIdx] || {};

  const toggleStageOpen = (stageKey) => {
    setOpenStages((prev) => ({ ...prev, [stageKey]: !prev[stageKey] }));
  };

  const allStagesOpen = openStages.stage1 && openStages.stage2 && openStages.stage3;
  const handleToggleAllStages = () => {
    const next = !allStagesOpen;
    setOpenStages({ stage1: next, stage2: next, stage3: next });
  };

  const chartTabItems = [
    { id: 'dice', label: 'A. Dice Progression' },
    { id: 'hd95', label: 'B. HD95 Progression' },
    { id: 'loss', label: 'C. Training Losses' },
    { id: 'adaptive', label: 'D. Adaptive λ & Checkpoints' },
  ];

  return (
    <div className="w-full min-w-0 max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6 text-[#111827] animate-fadeIn">
      {/* SECTION 1 / 3: TRAINING OVERVIEW HEADER + 10 VERIFIED KPI CARDS */}
      <section aria-labelledby="training-overview-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#111111]/20 pb-5">
          <div className="space-y-1.5 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded bg-white/40 border border-[#111111]/40 text-[#103B5C] text-[10px] font-mono font-bold uppercase tracking-wider">
                Training Dynamics &amp; Verified Audit
              </span>
              <span className="text-[11px] font-mono text-[#25313D] font-bold">
                Adaptive Self-Distillation UNETR &bull; {apiSyncStatus === 'live' ? 'Synced with Backend Telemetry' : 'Verified Report Archive'}
              </span>
              <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold border border-[#111111]/30 bg-white/50 text-[#103B5C]">
                Research Use Only
              </span>
            </div>
            <h1 id="training-overview-heading" className="text-xl sm:text-2xl font-bold text-[#103B5C] tracking-tight">
              Neuro Resonence AI — Training Dynamics &amp; Continual Curriculum
            </h1>
            <p className="text-xs text-[#25313D] max-w-3xl leading-relaxed">
              Full training provenance from the initial 50-subject pilot (40 train / 10 val) through 3 continual stages (+30 epochs across 1,141 directly trained unique patients; 1,151 total development cohort) evaluated on a zero-overlap 100-patient holdout validation set.
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => onNavigate && onNavigate('reports')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#399DBA] hover:bg-[#103B5C] border border-[#111111] text-white text-xs font-bold transition-all duration-200 shadow-xs cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Research Report</span>
            </button>
          </div>
        </div>

        {/* 10 Compact KPI Metric Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs font-mono">
          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Directly Trained Patients</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">1,141</div>
            <span className="text-[10px] text-[#25313D] font-sans block">40 pilot + 1,101 continual (1,151 dev)</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Validation Patients</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.validationPatients}</div>
            <span className="text-[10px] text-[#25313D] font-sans block">Zero-overlap fixed holdout</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Total Unique Accounted</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.totalUniquePatients.toLocaleString()}</div>
            <span className="text-[10px] text-[#25313D] font-sans block">De-duplicated cohort total</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Continual Stages</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.additionalStages} Stages</div>
            <span className="text-[10px] text-[#25313D] font-sans block">Progressive replay curriculum</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Additional Epochs</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.additionalEpochsCompleted} Epochs</div>
            <span className="text-[10px] text-[#25313D] font-sans block">10 epochs per stage</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Final Val Mean Dice</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.finalMeanDicePct}%</div>
            <span className="text-[10px] text-[#059669] font-sans font-semibold block">+5.49 pp from Stage 1</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Median Patient Dice</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.medianPatientDicePct}%</div>
            <span className="text-[10px] text-[#25313D] font-sans block">Across 100 val patients</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Finite-Only Mean HD95</span>
            <div className="text-lg font-bold text-[#103B5C] tabular-nums">{overviewValues.finalFiniteHd95Voxels} voxels</div>
            <span className="text-[10px] text-[#25313D] font-sans block">4 / 300 undefined excluded</span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/25 border border-[#111111]/30 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Training Status</span>
            <div className="text-lg font-bold text-[#059669] flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{overviewValues.trainingStatus}</span>
            </div>
            <span className="text-[10px] text-[#25313D] font-sans block">
              Runtime: {overviewValues.modelUnavailable ? 'USB / Model Unavailable' : overviewValues.backendOnline ? 'CUDA Loaded' : 'Report Verified'}
            </span>
          </div>

          <div className="p-3.5 rounded-lg bg-white/35 border border-[#111111]/50 space-y-1">
            <span className="text-[10px] text-[#25313D] uppercase font-bold block">Selected Checkpoint</span>
            <div className="text-lg font-bold text-[#103B5C]">{overviewValues.selectedCheckpoint}</div>
            <span className="text-[10px] text-[#25313D] font-sans block">390.10 MiB inference export</span>
          </div>
        </div>
      </section>

      {/* SECTION 4: DATASET-WISE TRAINING INFORMATION */}
      <section aria-labelledby="dataset-utilization-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#111111]/20 pb-3">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-[#103B5C]" />
            <h2 id="dataset-utilization-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
              Dataset Utilization &amp; Overlap Audit (3 Archives)
            </h2>
          </div>
          <span className="text-[11px] font-mono text-[#25313D] font-bold">
            Zero Double-Counting &bull; Strictly Separated Metric Scopes
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {DATASET_RELEASE_CARDS.map((ds) => (
            <article key={ds.id} className="card-transparent-interactive p-4 rounded-xl bg-white/20 border border-[#111111]/30 flex flex-col justify-between space-y-3">
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2 border-b border-[#111111]/15 pb-2">
                  <div>
                    <h3 className="text-base font-bold text-[#103B5C]">{ds.name}</h3>
                    <p className="text-[11px] font-mono font-bold text-[#25313D]">{ds.role}</p>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-white/50 border border-[#111111]/30 text-[10px] font-mono font-bold text-[#103B5C] shrink-0">
                    {ds.archiveSize}
                  </span>
                </div>

                <div className="space-y-1.5 text-xs">
                  <div>
                    <span className="text-[10px] font-mono uppercase text-[#25313D] font-bold block">Source Archive &amp; Count</span>
                    <p className="text-[#111827] font-medium">{ds.archiveLabel} &mdash; {ds.subjectsSummary}</p>
                  </div>
                  <div>
                    <span className="text-[10px] font-mono uppercase text-[#25313D] font-bold block">Allocation &amp; Utilization</span>
                    <p className="text-[#25313D] leading-relaxed">{ds.allocationSummary}</p>
                  </div>
                  <p className="text-[11px] text-[#25313D] leading-relaxed">{ds.utilizationDetail}</p>
                </div>
              </div>

              <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/25 space-y-1 text-[11px]">
                <span className="text-[10px] font-mono font-bold uppercase text-[#103B5C] block">
                  {ds.separateMetricLabel}
                </span>
                <p className="text-[#111827] leading-snug font-medium">{ds.historicalSummary}</p>
                <p className="text-[10px] text-[#25313D]">{ds.separationNote}</p>
              </div>
            </article>
          ))}
        </div>

        <div className="p-3 rounded-lg bg-white/30 border border-[#111111]/25 text-[11px] text-[#25313D] leading-relaxed flex items-start gap-2">
          <Info className="w-4 h-4 text-[#103B5C] shrink-0 mt-0.5" />
          <p>
            <strong className="text-[#103B5C]">Dataset Interpretive Note:</strong> Archive labels (BraTS2021, BraTS2022, BraTS2023) denote locally stored repackaged archives and overlap audits, not three independently trained official release models. Stage 1–3 holdout Dice scores belong to continual training checkpoints evaluated on the unified 100-patient validation split, not separate per-archive evaluations.
          </p>
        </div>
      </section>

      {/* SECTION 5: TRAINING STAGE COMPARISON (INDEPENDENTLY EXPANDABLE STAGES) */}
      <section aria-labelledby="stage-comparison-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#111111]/20 pb-3">
          <div>
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-[#103B5C]" />
              <h2 id="stage-comparison-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
                Continual Training Stage Comparison (Stages 1 → 3)
              </h2>
            </div>
            <p className="text-xs text-[#25313D] mt-1">
              <strong className="text-[#103B5C]">Replay Training Explained:</strong> Previously learned cases (100 replay patients in Stages 2 and 3) are reused alongside newly introduced patients during continual fine-tuning so the model retains earlier knowledge while expanding coverage.
            </p>
          </div>

          <button
            type="button"
            onClick={handleToggleAllStages}
            aria-expanded={allStagesOpen}
            className="self-start sm:self-auto px-3 py-1.5 rounded-lg bg-white/35 hover:bg-white/60 border border-[#111111]/40 text-xs font-mono font-bold text-[#103B5C] transition-colors cursor-pointer shrink-0"
          >
            {allStagesOpen ? 'Collapse All Stages' : 'Expand All Stages'}
          </button>
        </div>

        <div className="space-y-3">
          {stageCards.map((st) => {
            const isOpen = openStages[st.key];
            return (
              <details
                key={st.key}
                open={isOpen}
                className="rounded-xl bg-white/25 border border-[#111111]/35 overflow-hidden transition-all"
              >
                <summary
                  onClick={(e) => {
                    e.preventDefault();
                    toggleStageOpen(st.key);
                  }}
                  aria-expanded={isOpen}
                  className="list-none cursor-pointer p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-white/30 transition-colors"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <ChevronDown className={`w-4 h-4 text-[#103B5C] shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-0' : '-rotate-90'}`} />
                    <span className="font-bold text-sm text-[#103B5C]">{st.title}</span>
                    <span className="text-xs text-[#25313D] font-mono truncate">{st.subtitle}</span>
                    {st.selectedFinal && (
                      <span className="px-2 py-0.5 rounded bg-[#103B5C] text-white text-[10px] font-mono font-bold uppercase shrink-0">
                        Selected Final Model
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-xs font-mono shrink-0 pl-6 sm:pl-0">
                    <span className="px-2 py-0.5 rounded bg-white/50 border border-[#111111]/25 text-[#103B5C] font-bold">
                      Mean {(st.finalMetrics.meanDice * 100).toFixed(2)}%
                    </span>
                    <span className="px-2 py-0.5 rounded bg-white/50 border border-[#111111]/25 text-[#111827] font-bold">
                      Finite HD95: {st.finalMetrics.finiteHd95Voxels.toFixed(2)} vox
                    </span>
                    <span className="text-[#25313D] font-bold">Best Ep {st.bestCheckpointEpoch}</span>
                  </div>
                </summary>

                <div className="p-4 pt-3 border-t border-[#111111]/15 bg-white/15 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs font-mono">
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">New / Replay</span>
                    <strong className="text-[#103B5C]">{st.newTrainingPatients} new / {st.replayPatients} replay</strong>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">Stage Train / Val</span>
                    <strong className="text-[#103B5C]">{st.totalStageTrainingPatients} train / {st.validationPatients} val</strong>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">Epochs / Best</span>
                    <strong className="text-[#103B5C]">{st.epochsCompleted} completed / Ep {st.bestCheckpointEpoch}</strong>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">WT / TC / ET Dice</span>
                    <strong className="text-[#103B5C]">
                      {(st.finalMetrics.wtDice * 100).toFixed(2)}% / {(st.finalMetrics.tcDice * 100).toFixed(2)}% / {(st.finalMetrics.etDice * 100).toFixed(2)}%
                    </strong>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">Undefined HD95</span>
                    <strong className="text-[#103B5C]">{st.finalMetrics.undefinedHd95Regions} region evals</strong>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white/40 border border-[#111111]/20">
                    <span className="text-[10px] text-[#25313D] block font-bold uppercase">Stage Duration</span>
                    <strong className="text-[#103B5C]">~{st.durationMinutes.toFixed(2)} min</strong>
                  </div>
                </div>
              </details>
            );
          })}
        </div>
      </section>

      {/* SECTION 6: INTERACTIVE TRAINING CHARTS (A, B, C, D) */}
      <section aria-labelledby="interactive-charts-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-5">
        <div className="flex flex-col gap-3 border-b border-[#111111]/20 pb-4">
          <div className="space-y-1 min-w-0">
            <h2 id="interactive-charts-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
              Interactive Training &amp; Validation Trajectories
            </h2>
            <p className="text-xs text-[#25313D]">
              Hover or click any epoch marker to inspect verified per-epoch logs. Highlighted peak dot marks the selected best checkpoint epoch.
            </p>
          </div>

          {/* Responsive accessible tablist: wraps seamlessly on constrained viewports to eliminate clipping */}
          <div
            role="tablist"
            aria-label="Training chart categories"
            className="flex flex-wrap items-center gap-1.5 p-1 rounded-lg bg-white/25 border border-[#111111] text-xs font-mono max-w-full"
          >
            {chartTabItems.map((tab) => {
              const selected = activeChartTab === tab.id;
              return (
                <button
                  key={tab.id}
                  id={`chart-tab-${tab.id}`}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setActiveChartTab(tab.id)}
                  className={`px-3 py-1.5 rounded-md transition-colors cursor-pointer font-bold border-b-2 text-center whitespace-nowrap ${
                    selected
                      ? 'bg-[#103B5C] text-white border-[#399DBA]'
                      : 'text-[#25313D] hover:text-[#103B5C] border-transparent'
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Sub-controls: Scope Selector & Metric Toggles */}
        <div role="tabpanel" aria-labelledby={`chart-tab-${activeChartTab}`} className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Scope Filter */}
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
              <span className="text-[#25313D] font-bold mr-1">Stage / Cohort:</span>
              {(activeChartTab === 'dice' || activeChartTab === 'hd95'
                ? [
                    { id: 'all_stages', label: 'All 3 Stages (30 Ep)' },
                    { id: 'stage1', label: 'Stage 1 (Best Ep 9)' },
                    { id: 'stage2', label: 'Stage 2 (Best Ep 8)' },
                    { id: 'stage3', label: 'Stage 3 (Best Ep 8)' },
                    { id: 'pilot', label: 'Pilot 50-Subj (Hist)' },
                  ]
                : [
                    { id: 'all_stages', label: 'All 3 Stages (30 Ep)' },
                    { id: 'stage1', label: 'Stage 1 (lr=1e-4)' },
                    { id: 'stage2', label: 'Stage 2 (lr=5e-5)' },
                    { id: 'stage3', label: 'Stage 3 (lr=5e-5)' },
                    { id: 'pilot_adaptive', label: 'Pilot Adaptive' },
                    ...(activeChartTab === 'loss' ? [{ id: 'pilot_baseline', label: 'Pilot Baseline (Val Loss)' }] : []),
                  ]
              ).map((opt) => {
                const currentScope = activeChartTab === 'dice' || activeChartTab === 'hd95' ? stageScope : lossSourceScope;
                const active = currentScope === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => (activeChartTab === 'dice' || activeChartTab === 'hd95' ? setStageScope(opt.id) : setLossSourceScope(opt.id))}
                    className={`px-2.5 py-1 rounded border text-[11px] font-bold cursor-pointer transition-colors ${
                      active
                        ? 'bg-[#103B5C] text-white border-[#111111]'
                        : 'bg-white/30 text-[#25313D] border-[#111111]/30 hover:text-[#103B5C]'
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>

            {/* Individual Metric Toggles */}
            {activeChartTab === 'dice' && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                {[
                  { key: 'mean', label: 'Mean Dice', color: '#103B5C' },
                  { key: 'wt', label: 'Whole Tumor (WT)', color: '#B45309' },
                  { key: 'tc', label: 'Tumor Core (TC)', color: '#DC2626' },
                  { key: 'et', label: 'Enhancing (ET)', color: '#0891B2' },
                ].map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    aria-pressed={diceSeriesVisible[t.key]}
                    onClick={() => {
                      const next = { ...diceSeriesVisible, [t.key]: !diceSeriesVisible[t.key] };
                      if (Object.values(next).some(Boolean)) setDiceSeriesVisible(next);
                    }}
                    className={`inline-flex items-center gap-1.5 px-2 py-1 rounded border cursor-pointer font-bold ${
                      diceSeriesVisible[t.key] ? 'bg-white/60 border-[#111111] text-[#111827]' : 'bg-white/15 border-[#111111]/20 text-[#25313D]/60 line-through'
                    }`}
                  >
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: t.color }} />
                    <span>{t.label}</span>
                  </button>
                ))}
              </div>
            )}

            {activeChartTab === 'loss' && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                {[
                  { key: 'total', label: 'Total', color: '#103B5C' },
                  { key: 'seg', label: 'Seg', color: '#399DBA' },
                  { key: 'ot', label: 'Tokenizer', color: '#059669' },
                  { key: 'dp', label: 'Dense', color: '#7C3AED' },
                  { key: 'mod', label: 'MOD', color: '#B45309' },
                  ...(lossSourceScope === 'pilot_baseline' ? [{ key: 'val', label: 'Val Loss', color: '#DC2626' }] : []),
                ].map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    aria-pressed={lossSeriesVisible[t.key]}
                    onClick={() => {
                      const next = { ...lossSeriesVisible, [t.key]: !lossSeriesVisible[t.key] };
                      if (Object.values(next).some(Boolean)) setLossSeriesVisible(next);
                    }}
                    className={`inline-flex items-center gap-1.5 px-2 py-1 rounded border cursor-pointer font-bold ${
                      lossSeriesVisible[t.key] ? 'bg-white/60 border-[#111111] text-[#111827]' : 'bg-white/15 border-[#111111]/20 text-[#25313D]/60 line-through'
                    }`}
                  >
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: t.color }} />
                    <span>{t.label}</span>
                  </button>
                ))}
              </div>
            )}

            {activeChartTab === 'adaptive' && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                {[
                  { key: 'ot', label: 'λ_ot', color: '#103B5C' },
                  { key: 'dp', label: 'λ_dp', color: '#399DBA' },
                  { key: 'lr', label: 'LR View Only', color: '#059669' },
                ].map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    aria-pressed={adaptiveSeriesVisible[t.key]}
                    onClick={() => {
                      if (t.key === 'lr') {
                        setAdaptiveSeriesVisible({ ot: false, dp: false, lr: true });
                      } else {
                        const next = { ...adaptiveSeriesVisible, lr: false, [t.key]: !adaptiveSeriesVisible[t.key] };
                        if (!next.ot && !next.dp) next.ot = true;
                        setAdaptiveSeriesVisible(next);
                      }
                    }}
                    className={`inline-flex items-center gap-1.5 px-2 py-1 rounded border cursor-pointer font-bold ${
                      adaptiveSeriesVisible[t.key] ? 'bg-white/60 border-[#111111] text-[#111827]' : 'bg-white/15 border-[#111111]/20 text-[#25313D]/60'
                    }`}
                  >
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: t.color }} />
                    <span>{t.label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Chart B Historical vs Corrected Finite-Only Distinction */}
          {activeChartTab === 'hd95' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 p-3.5 rounded-xl bg-white/35 border border-[#111111]/30 text-xs">
              <div className="lg:col-span-2 space-y-1">
                <span className="text-[10px] font-mono font-bold uppercase text-[#DC2626] block">
                  Chart Protocol Notice: Historical Per-Epoch Log vs. Corrected Evaluation Protocol
                </span>
                <p className="text-[#25313D] leading-relaxed">
                  The curve below plots raw per-epoch validation HD95 logged during training runs (Stage 1–3 raw logs or 50-subject pilot mm logs). They are <strong>not</strong> the corrected finite-only post-hoc evaluation protocol shown on the right.
                </p>
              </div>
              <div className="p-2.5 rounded-lg bg-white/60 border border-[#111111]/30 font-mono space-y-1">
                <span className="text-[10px] uppercase font-bold text-[#103B5C] block">Corrected Finite-Only HD95 (Evaluated)</span>
                <div className="flex justify-between text-[11px]"><span>Stage 1 (Ep 9):</span><strong>37.20 voxels</strong></div>
                <div className="flex justify-between text-[11px]"><span>Stage 2 (Ep 8):</span><strong>26.07 voxels</strong></div>
                <div className="flex justify-between text-[11px] text-[#103B5C]"><span>Stage 3 (Ep 8):</span><strong>20.80 voxels</strong></div>
              </div>
            </div>
          )}

          {/* Chart C Validation Loss Availability Notice */}
          {activeChartTab === 'loss' && (
            <div className="px-3 py-2 rounded-lg bg-white/30 border border-[#111111]/20 text-[11px] font-mono text-[#25313D] flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong className="text-[#103B5C]">Recorded Validation Loss:</strong>{' '}
                {lossSourceScope === 'pilot_baseline'
                  ? 'Displayed from baseline training history (0.9889 → 0.7636 across Epochs 1–10).'
                  : 'Not recorded in Adaptive Stage 1–3 or Pilot Adaptive training CSVs (switch to "Pilot Baseline (Val Loss)" to inspect recorded val_loss).'}
              </span>
              <span className="font-bold text-[#103B5C]">All plotted losses are uninterpolated CSV measurements</span>
            </div>
          )}

          {/* Main Interactive PeakChart Canvas */}
          <div className="p-4 rounded-xl bg-white/25 border border-[#111111]/30 space-y-3">
            <div className="h-64 sm:h-80 w-full relative">
              <PeakChart
                series={chartModel.series}
                yAxisLabels={chartModel.yAxisLabels}
                xAxisLabels={chartModel.xAxisLabels}
                padding={CHART_PADDING}
                selectedIndex={safeIdx}
                hoveredIndex={hoveredPointIndex}
                onHoverIndex={(idx) => setHoveredPointIndex(idx)}
                onSelectIndex={(idx) => idx !== null && setSelectedPointIndex(idx)}
                peakPoint={chartModel.peakPoint}
                unit={chartModel.unit}
                formatValue={chartModel.formatValue}
                className="h-full"
              />
            </div>

            {/* Scrubber Readout & Best-Epoch Quick Jump Strip */}
            <div className="pt-3 border-t border-[#111111]/20 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs font-mono">
              <div className="flex flex-wrap items-center gap-3">
                <span className="px-2 py-0.5 rounded bg-white/60 border border-[#111111]/30 font-bold text-[#103B5C]">
                  {activeRow.stageLabel || `Epoch ${activeRow.epoch || 1}`}
                  {activeRow.isBestEpoch ? ' ★ Best Checkpoint' : ''}
                </span>
                {activeChartTab === 'adaptive' && activeRow.lr != null && (
                  <span className="text-[#25313D] font-bold">Configured LR: {activeRow.lr}</span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 text-[11px]">
                <span className="text-[#25313D] font-bold">Best Epochs:</span>
                {(activeChartTab === 'dice' || activeChartTab === 'hd95' ? stageScope === 'all_stages' : lossSourceScope === 'all_stages') ? (
                  <>
                    <button type="button" onClick={() => setSelectedPointIndex(8)} className="px-2 py-0.5 rounded bg-white/40 border border-[#111111]/30 hover:bg-white/70 font-bold text-[#103B5C] cursor-pointer">
                      S1 Ep 9
                    </button>
                    <button type="button" onClick={() => setSelectedPointIndex(17)} className="px-2 py-0.5 rounded bg-white/40 border border-[#111111]/30 hover:bg-white/70 font-bold text-[#103B5C] cursor-pointer">
                      S2 Ep 8
                    </button>
                    <button type="button" onClick={() => setSelectedPointIndex(27)} className="px-2 py-0.5 rounded bg-[#103B5C] text-white border border-[#111111] font-bold cursor-pointer">
                      S3 Ep 8 (Final)
                    </button>
                  </>
                ) : (
                  <span className="font-bold text-[#103B5C]">
                    Point {safeIdx + 1} / {chartModel.rows.length}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 7: MODEL PERFORMANCE IMPROVEMENT (STAGE 1 -> STAGE 3) */}
      <section aria-labelledby="performance-improvement-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#111111]/20 pb-3">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-[#059669]" />
            <h2 id="performance-improvement-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
              Continual Improvement: Stage 1 → Stage 3
            </h2>
          </div>
          <span className="text-[11px] font-mono text-[#25313D] font-bold">
            Total Additional Stage Duration: {STAGE1_TO_STAGE3_IMPROVEMENT.totalDurationText} (~{STAGE1_TO_STAGE3_IMPROVEMENT.totalDurationMinutes} min)
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs font-mono">
          {[
            {
              title: 'Mean Validation Dice',
              from: '75.81%',
              to: '81.30%',
              delta: '+5.49 pp',
              pct: 81.3,
              explain: 'Higher Dice reflects stronger volumetric overlap with reference tumor contours.',
            },
            {
              title: 'Whole Tumor (WT) Dice',
              from: '83.83%',
              to: '88.07%',
              delta: '+4.24 pp',
              pct: 88.07,
              explain: 'Captures total affected lesion envelope including surrounding edema.',
            },
            {
              title: 'Tumor Core (TC) Dice',
              from: '72.05%',
              to: '79.97%',
              delta: '+7.92 pp',
              pct: 79.97,
              explain: 'Substantial core delineation improvement after continual replay curriculum.',
            },
            {
              title: 'Enhancing Tumor (ET) Dice',
              from: '71.54%',
              to: '75.87%',
              delta: '+4.33 pp',
              pct: 75.87,
              explain: 'Improved overlap on small, irregular gadolinium-enhancing focal lesions.',
            },
            {
              title: 'Finite-Only Mean HD95',
              from: '37.20 vox',
              to: '20.80 vox',
              delta: '-44.1% error',
              pct: 55.9,
              isReduction: true,
              explain: 'Lower HD95 indicates tighter boundary surface agreement and fewer spatial outliers.',
            },
            {
              title: 'Total Continual Training Time',
              from: 'Stage 1–3',
              to: '7h 44m',
              delta: '30 epochs total',
              pct: 100,
              explain: '172.21 min (Stage 1) + 157.37 min (Stage 2) + 134.44 min (Stage 3) across 3 stages.',
            },
          ].map((item) => (
            <div key={item.title} className="p-4 rounded-xl bg-white/25 border border-[#111111]/30 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-[#103B5C]">{item.title}</span>
                <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 text-[10px] font-bold">
                  {item.delta}
                </span>
              </div>
              <div className="text-base font-bold text-[#111827]">
                {item.from} &rarr; <span className="text-[#103B5C]">{item.to}</span>
              </div>
              <div className="w-full h-2 rounded-full bg-white/50 border border-[#111111]/20 overflow-hidden">
                <div
                  className={`h-full rounded-full ${item.isReduction ? 'bg-[#059669]' : 'bg-[#103B5C]'}`}
                  style={{ width: `${Math.min(100, item.pct)}%` }}
                />
              </div>
              <p className="text-[11px] font-sans text-[#25313D] leading-snug">{item.explain}</p>
            </div>
          ))}
        </div>
      </section>

      {/* SECTIONS 8, 9 & 11: INDEPENDENT TWO-COLUMN LAYOUT (LEFT: DISTRIBUTION + OPTIMIZATION | RIGHT: TUMOR REGIONS) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* LEFT COLUMN: PATIENT DISTRIBUTION + FINAL CHECKPOINT OPTIMIZATION */}
        <div className="lg:col-span-7 flex flex-col gap-6 min-w-0">
          {/* SECTION 8: PATIENT-LEVEL PERFORMANCE ANALYSIS */}
          <section aria-labelledby="patient-distribution-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
              <div className="flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-[#103B5C]" />
                <h2 id="patient-distribution-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
                  Patient-Level Stage 3 Distribution (n = 100)
                </h2>
              </div>
              <span className="text-[11px] font-mono text-[#25313D] font-bold">All Holdout Cases Shown</span>
            </div>

            <div className="space-y-3">
              {PATIENT_LEVEL_STAGE3_DISTRIBUTION.buckets.map((b) => (
                <div key={b.id} className="space-y-1 text-xs font-mono">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#111827]">{b.label}</span>
                    <span className="text-[#103B5C] font-bold text-right">
                      {b.count} patients <span className="text-[#25313D] font-normal font-sans">({b.note})</span>
                    </span>
                  </div>
                  <div className="w-full h-3 rounded-full bg-white/50 border border-[#111111]/25 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${(b.count / 100) * 100}%`, backgroundColor: b.tone }}
                    />
                  </div>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-2 border-t border-[#111111]/15 text-xs font-mono">
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[10px] text-[#25313D] block font-bold">Mean / Median</span>
                <strong className="text-[#103B5C]">{PATIENT_LEVEL_STAGE3_DISTRIBUTION.meanDicePct.toFixed(2)}% / {PATIENT_LEVEL_STAGE3_DISTRIBUTION.medianDicePct.toFixed(2)}%</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[10px] text-[#25313D] block font-bold">High / Low Patient</span>
                <strong className="text-[#103B5C]">{PATIENT_LEVEL_STAGE3_DISTRIBUTION.highestDicePct.toFixed(2)}% / {PATIENT_LEVEL_STAGE3_DISTRIBUTION.lowestDicePct.toFixed(2)}%</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[10px] text-[#25313D] block font-bold">Std Deviation</span>
                <strong className="text-[#103B5C]">{PATIENT_LEVEL_STAGE3_DISTRIBUTION.stdDevPctPts.toFixed(2)} pp</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[10px] text-[#25313D] block font-bold">&ge;80% / &ge;90% Dice</span>
                <strong className="text-[#103B5C]">{PATIENT_LEVEL_STAGE3_DISTRIBUTION.countAtLeast80} / {PATIENT_LEVEL_STAGE3_DISTRIBUTION.countAtLeast90} patients</strong>
              </div>
            </div>
          </section>

          {/* SECTION 11: FINAL MODEL OPTIMIZATION (Positioned Directly Under Patient Distribution) */}
          <section aria-labelledby="optimization-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
              <div className="flex items-center gap-2">
                <Minimize2 className="w-4 h-4 text-[#103B5C]" />
                <h2 id="optimization-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
                  Final Checkpoint Optimization
                </h2>
              </div>
              <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 text-[10px] font-mono font-bold">
                -{CHECKPOINT_OPTIMIZATION_DATA.sizeReductionPct.toFixed(2)}% Size
              </span>
            </div>

            {/* Horizontal Size Comparison Bars */}
            <div className="space-y-3 text-xs font-mono">
              <div className="space-y-1">
                <div className="flex justify-between gap-2">
                  <span className="font-bold text-[#25313D]">Original Training Checkpoint</span>
                  <strong className="text-[#111827] text-right">{CHECKPOINT_OPTIMIZATION_DATA.originalSizeLabel} ({CHECKPOINT_OPTIMIZATION_DATA.originalSizeMiB.toFixed(2)} MiB)</strong>
                </div>
                <div className="w-full h-3.5 rounded-full bg-white/50 border border-[#111111]/30 overflow-hidden">
                  <div className="h-full bg-[#25313D] rounded-full" style={{ width: '100%' }} />
                </div>
              </div>

              <div className="space-y-1">
                <div className="flex justify-between gap-2">
                  <span className="font-bold text-[#103B5C]">Deployment Checkpoint (Inference-Only)</span>
                  <strong className="text-[#103B5C] text-right">{CHECKPOINT_OPTIMIZATION_DATA.deploymentSizeLabel}</strong>
                </div>
                <div className="w-full h-3.5 rounded-full bg-white/50 border border-[#111111]/30 overflow-hidden">
                  <div
                    className="h-full bg-[#399DBA] rounded-full"
                    style={{
                      width: `${((CHECKPOINT_OPTIMIZATION_DATA.deploymentSizeMiB / CHECKPOINT_OPTIMIZATION_DATA.originalSizeMiB) * 100).toFixed(2)}%`,
                    }}
                  />
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-[11px] font-mono">
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[#25313D] block">Quantization / Precision</span>
                <strong className="text-[#103B5C]">{CHECKPOINT_OPTIMIZATION_DATA.quantization} &bull; {CHECKPOINT_OPTIMIZATION_DATA.weightPrecision}</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[#25313D] block">Verified Tensors</span>
                <strong className="text-[#103B5C]">{CHECKPOINT_OPTIMIZATION_DATA.verifiedTensors}</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[#25313D] block">Equivalence Tests</span>
                <strong className="text-[#103B5C]">{CHECKPOINT_OPTIMIZATION_DATA.equivalenceTests} (max diff {CHECKPOINT_OPTIMIZATION_DATA.maxNumericalDiff})</strong>
              </div>
              <div className="p-2.5 rounded-lg bg-white/35 border border-[#111111]/25">
                <span className="text-[#25313D] block">SHA-256 Integrity</span>
                <strong className="text-[#059669]">{CHECKPOINT_OPTIMIZATION_DATA.sha256Verification}</strong>
              </div>
            </div>
          </section>
        </div>

        {/* RIGHT COLUMN: STAGE 3 TUMOR-REGION PERFORMANCE */}
        <div className="lg:col-span-5 flex flex-col gap-6 min-w-0">
          {/* SECTION 9: TUMOR-REGION PERFORMANCE (3 DEDICATED CARDS) */}
          <section aria-labelledby="region-performance-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-3.5">
            <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
              <h2 id="region-performance-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
                Stage 3 Tumor-Region Performance
              </h2>
              <span className="text-[11px] font-mono text-[#25313D] font-bold">n = 100 Val</span>
            </div>

            <div className="space-y-3">
              {TUMOR_REGION_STAGE3_CARDS.map((reg) => (
                <div key={reg.code} className="p-3.5 rounded-xl bg-white/25 border border-[#111111]/30 space-y-2 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: reg.color }} />
                      <span className="font-bold text-[#103B5C]">{reg.title}</span>
                    </div>
                    <span className="font-mono text-[11px] font-bold text-[#111827] text-right">
                      HD95: {reg.finiteHd95Voxels.toFixed(2)} vox ({reg.validCount}/100 valid)
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 font-mono">
                    <div className="p-2 rounded bg-white/45 border border-[#111111]/20">
                      <span className="text-[10px] text-[#25313D] block font-bold">Overall Dice</span>
                      <strong className="text-sm text-[#103B5C]">{reg.overallDicePct.toFixed(2)}%</strong>
                    </div>
                    <div className="p-2 rounded bg-white/45 border border-[#111111]/20">
                      <span className="text-[10px] text-[#25313D] block font-bold">Target-Present Dice</span>
                      <strong className="text-sm text-[#103B5C]">{reg.targetPresentDicePct.toFixed(2)}%</strong>
                    </div>
                  </div>

                  <p className="text-[11px] text-[#25313D] leading-snug">{reg.description}</p>
                  <p className="text-[10px] font-mono text-[#25313D]">{reg.scopeNote}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>

      {/* SECTION 10: FULL-WIDTH EXPANDABLE TRAINING & EVALUATION CONFIGURATION (2 BALANCED INTERNAL COLUMNS) */}
      <section aria-labelledby="tech-specs-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-3">
        <details open={specsOpen} className="group">
          <summary
            onClick={(e) => {
              e.preventDefault();
              setSpecsOpen((p) => !p);
            }}
            aria-expanded={specsOpen}
            className="list-none cursor-pointer flex items-center justify-between gap-3 border-b border-[#111111]/20 pb-3"
          >
            <div className="flex items-center gap-2">
              <ChevronDown className={`w-4 h-4 text-[#103B5C] transition-transform duration-200 ${specsOpen ? 'rotate-0' : '-rotate-90'}`} />
              <Cpu className="w-4 h-4 text-[#103B5C]" />
              <span id="tech-specs-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
                Training &amp; Evaluation Configuration
              </span>
            </div>
            <span className="text-[11px] font-mono text-[#25313D] font-bold shrink-0">
              {specsOpen ? 'Click to Collapse' : 'Click to Expand Specs'}
            </span>
          </summary>

          <div className="pt-4 grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
            {TECHNICAL_SPECIFICATIONS_GROUPS.map((grp) => (
              <div key={grp.group} className="space-y-2 min-w-0">
                <div className="text-[11px] font-mono font-bold uppercase text-[#103B5C]">{grp.group}</div>
                <div className="divide-y divide-[#111111]/15 rounded-lg border border-[#111111]/25 bg-white/30">
                  {grp.rows.map((r) => (
                    <div key={r.label} className="px-3 py-2 flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-xs">
                      <span className="text-[#25313D] font-bold">{r.label}:</span>
                      <span className="font-mono font-bold text-[#103B5C] sm:text-right">{r.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </details>
        {!specsOpen && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1 text-[11px] font-mono text-[#25313D]">
            <div><strong className="text-[#103B5C]">Arch:</strong> UNETR &bull; PyTorch / MONAI</div>
            <div><strong className="text-[#103B5C]">State:</strong> 102,240,836 elements (194 tensors)</div>
            <div><strong className="text-[#103B5C]">ROI / LR:</strong> 96&sup3; &bull; 0.00005 (S2/S3)</div>
          </div>
        )}
      </section>

      {/* SECTION 12: SCIENTIFIC EVALUATION TRANSPARENCY */}
      <section aria-labelledby="transparency-heading" className="card-transparent rounded-xl p-5 sm:p-6 space-y-3">
        <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-[#103B5C]" />
            <h2 id="transparency-heading" className="text-sm font-bold text-[#103B5C] uppercase font-mono tracking-wider">
              Scientific Evaluation Transparency &amp; Limitations
            </h2>
          </div>
          <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded bg-white/50 border border-[#111111]/30 text-[#103B5C]">
            Research Use Only
          </span>
        </div>

        <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs text-[#25313D] leading-relaxed">
          {SCIENTIFIC_LIMITATIONS_ITEMS.map((item, idx) => (
            <li key={idx} className="p-3 rounded-lg bg-white/25 border border-[#111111]/20 flex items-start gap-2">
              <span className="font-mono font-bold text-[#103B5C] shrink-0">{idx + 1}.</span>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
