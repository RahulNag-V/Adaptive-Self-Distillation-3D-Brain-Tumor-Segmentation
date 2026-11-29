import React, { useState, useEffect } from 'react';
import {
  Cpu,
  Layers,
  BarChart3,
  CheckCircle2,
  Sparkles,
  FileText,
  TrendingUp,
} from 'lucide-react';
import { fetchModelComparison } from '../api/benchmarks';
import { useVoice } from '../voice/VoiceContext';
import {
  VERIFIED_STAGE3_MODEL,
  VERIFIED_STAGE3_PROGRESSION,
  VERIFIED_STAGE3_DISTRIBUTION,
} from '../utils/verifiedModelStats';

// Historical 50-subject pilot ablation fallback (strictly separate from 100-patient Stage 3 validation)
const FALLBACK_PILOT_BENCHMARK = {
  "Baseline UNETR": {
    WT_dice: 0.7525,
    TC_dice: 0.6520,
    ET_dice: 0.6615,
    mean_dice: 0.6887,
    WT_hd95: 75.3469,
    TC_hd95: 88.1820,
    ET_hd95: 86.0923,
    mean_hd95: 83.2071,
    parameters: '92.8M',
    gflops: '83.2',
    distillation: 'None (Standard ViT)',
    loss_formulation: 'DiceCELoss (Soft Dice + CE)',
    checkpoint: 'checkpoints/baseline/epoch_10.pth',
    type: 'baseline',
  },
  "Online Tokenizer": {
    WT_dice: 0.5324,
    TC_dice: 0.7022,
    ET_dice: 0.7454,
    mean_dice: 0.6600,
    WT_hd95: 76.3887,
    TC_hd95: 76.6335,
    ET_hd95: 79.4056,
    mean_hd95: 77.4759,
    parameters: '93.4M',
    gflops: '84.1',
    distillation: 'Online Token Alignment',
    loss_formulation: 'DiceCELoss + 2.0 * L_Cosine',
    checkpoint: 'checkpoints/online_tokenizer/epoch_10.pth',
    type: 'ablation',
  },
  "Dense Predictor": {
    WT_dice: 0.4815,
    TC_dice: 0.6714,
    ET_dice: 0.6706,
    mean_dice: 0.6078,
    WT_hd95: 76.8924,
    TC_hd95: 83.3242,
    ET_hd95: 84.6877,
    mean_hd95: 81.6347,
    parameters: '94.1M',
    gflops: '85.3',
    distillation: 'Dense Feature Alignment',
    loss_formulation: 'DiceCELoss + 1.58 * L_Dense',
    checkpoint: 'checkpoints/dense_predictor/epoch_10.pth',
    type: 'ablation',
  },
  "Full MOD": {
    WT_dice: 0.6180,
    TC_dice: 0.5866,
    ET_dice: 0.5309,
    mean_dice: 0.5785,
    WT_hd95: 74.3392,
    TC_hd95: 87.7911,
    ET_hd95: 87.9167,
    mean_hd95: 83.3490,
    parameters: '94.7M',
    gflops: '86.2',
    distillation: 'Multi-Objective (Static Weights)',
    loss_formulation: 'DiceCELoss + 1.0 * L_OT + 1.0 * L_DP',
    checkpoint: 'checkpoints/mod/epoch_09.pth',
    type: 'comparative',
  },
  "Adaptive MOD": {
    WT_dice: 0.5139,
    TC_dice: 0.6690,
    ET_dice: 0.6808,
    mean_dice: 0.6213,
    WT_hd95: 74.9393,
    TC_hd95: 82.4491,
    ET_hd95: 83.9553,
    mean_hd95: 80.4479,
    parameters: '102.2M (194 tensors / 102,240,836 elements)',
    gflops: '86.2',
    distillation: 'Adaptive Self-Distillation (Historical Pilot)',
    loss_formulation: 'DiceCELoss + lambda_ot(t)*L_OT + lambda_dp(t)*L_DP',
    checkpoint: 'checkpoints/adaptive/best.pth (Pilot Archive)',
    type: 'proposed',
  },
};

function normalizeStageReports(apiReports, activeVerifiedStats) {
  const s1 = apiReports?.stage1 || {};
  const s2 = apiReports?.stage2 || {};
  const s3 = apiReports?.stage3 || {};

  return {
    "Stage 1": {
      stageKey: 'stage1',
      label: 'Stage 1 Curriculum',
      distillation: 'Initial Stage 1 Self-Distillation',
      WT_dice: s1.WT_dice ?? VERIFIED_STAGE3_PROGRESSION.stage1.wtDice,
      TC_dice: s1.TC_dice ?? VERIFIED_STAGE3_PROGRESSION.stage1.tcDice,
      ET_dice: s1.ET_dice ?? VERIFIED_STAGE3_PROGRESSION.stage1.etDice,
      WT_dice_present: s1.WT_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage1.wtDiceTargetPresent,
      TC_dice_present: s1.TC_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage1.tcDiceTargetPresent,
      ET_dice_present: s1.ET_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage1.etDiceTargetPresent,
      mean_dice: s1.mean_dice ?? VERIFIED_STAGE3_PROGRESSION.stage1.meanDice,
      mean_hd95: s1.mean_hd95_finite_only ?? VERIFIED_STAGE3_PROGRESSION.stage1.meanHd95FiniteVoxels,
      WT_hd95: s1.WT_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage1.wtHd95FiniteVoxels,
      TC_hd95: s1.TC_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage1.tcHd95FiniteVoxels,
      ET_hd95: s1.ET_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage1.etHd95FiniteVoxels,
      undefined_hd95: s1.undefined_hd95_regions ?? VERIFIED_STAGE3_PROGRESSION.stage1.undefinedHd95Regions,
      parameters: VERIFIED_STAGE3_MODEL.stateElementsFormatted,
      gflops: '86.2',
      sizeMib: VERIFIED_STAGE3_MODEL.modelSizeMiB,
      loss_formulation: 'Stage 1 Foundation + Adaptive Self-Distillation',
      checkpoint: s1.checkpoint || VERIFIED_STAGE3_PROGRESSION.stage1.checkpoint,
      type: 'baseline',
    },
    "Stage 2": {
      stageKey: 'stage2',
      label: 'Stage 2 Curriculum',
      distillation: 'Progressive Stage 2 Distillation Refinement',
      WT_dice: s2.WT_dice ?? VERIFIED_STAGE3_PROGRESSION.stage2.wtDice,
      TC_dice: s2.TC_dice ?? VERIFIED_STAGE3_PROGRESSION.stage2.tcDice,
      ET_dice: s2.ET_dice ?? VERIFIED_STAGE3_PROGRESSION.stage2.etDice,
      WT_dice_present: s2.WT_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage2.wtDiceTargetPresent,
      TC_dice_present: s2.TC_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage2.tcDiceTargetPresent,
      ET_dice_present: s2.ET_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage2.etDiceTargetPresent,
      mean_dice: s2.mean_dice ?? VERIFIED_STAGE3_PROGRESSION.stage2.meanDice,
      mean_hd95: s2.mean_hd95_finite_only ?? VERIFIED_STAGE3_PROGRESSION.stage2.meanHd95FiniteVoxels,
      WT_hd95: s2.WT_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage2.wtHd95FiniteVoxels,
      TC_hd95: s2.TC_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage2.tcHd95FiniteVoxels,
      ET_hd95: s2.ET_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage2.etHd95FiniteVoxels,
      undefined_hd95: s2.undefined_hd95_regions ?? VERIFIED_STAGE3_PROGRESSION.stage2.undefinedHd95Regions,
      parameters: VERIFIED_STAGE3_MODEL.stateElementsFormatted,
      gflops: '86.2',
      sizeMib: VERIFIED_STAGE3_MODEL.modelSizeMiB,
      loss_formulation: 'Stage 2 Progressive Curriculum + Dynamic EMA Weights',
      checkpoint: s2.checkpoint || VERIFIED_STAGE3_PROGRESSION.stage2.checkpoint,
      type: 'ablation',
    },
    "Stage 3 (Ep 8)": {
      stageKey: 'stage3',
      label: 'Active Stage 3 (Epoch 8)',
      distillation: 'Selected Final Stage 3 Epoch 8 (student_state_dict)',
      WT_dice: s3.WT_dice ?? activeVerifiedStats?.validation_metrics?.WT_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.wtDice,
      TC_dice: s3.TC_dice ?? activeVerifiedStats?.validation_metrics?.TC_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.tcDice,
      ET_dice: s3.ET_dice ?? activeVerifiedStats?.validation_metrics?.ET_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.etDice,
      WT_dice_present: s3.WT_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage3.wtDiceTargetPresent,
      TC_dice_present: s3.TC_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage3.tcDiceTargetPresent,
      ET_dice_present: s3.ET_dice_target_present ?? VERIFIED_STAGE3_PROGRESSION.stage3.etDiceTargetPresent,
      mean_dice: s3.mean_dice ?? activeVerifiedStats?.validation_metrics?.mean_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.meanDice,
      mean_hd95: s3.mean_hd95_finite_only ?? activeVerifiedStats?.validation_metrics?.mean_hd95_finite_only_voxels ?? VERIFIED_STAGE3_PROGRESSION.stage3.meanHd95FiniteVoxels,
      WT_hd95: s3.WT_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage3.wtHd95FiniteVoxels,
      TC_hd95: s3.TC_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage3.tcHd95FiniteVoxels,
      ET_hd95: s3.ET_hd95_finite_mean ?? VERIFIED_STAGE3_PROGRESSION.stage3.etHd95FiniteVoxels,
      undefined_hd95: s3.undefined_hd95_regions ?? VERIFIED_STAGE3_PROGRESSION.stage3.undefinedHd95Regions,
      parameters: VERIFIED_STAGE3_MODEL.stateElementsFormatted,
      gflops: '86.2',
      sizeMib: activeVerifiedStats?.model_size_mib || VERIFIED_STAGE3_MODEL.modelSizeMiB,
      loss_formulation: 'DiceCELoss + Dynamic Adaptive MOD (+30 epochs, Epoch 8 Selected)',
      checkpoint: VERIFIED_STAGE3_MODEL.checkpointFilename,
      type: 'proposed',
    },
  };
}

export default function ModelLabPage({ onNavigate }) {
  const [cohortScope, setCohortScope] = useState('stage3'); // 'stage3' | 'pilot'
  const [stageBenchmarks, setStageBenchmarks] = useState(() => normalizeStageReports(null, null));
  const [stage3Stats, setStage3Stats] = useState(null);
  const [pilotBenchmarkData, setPilotBenchmarkData] = useState(FALLBACK_PILOT_BENCHMARK);
  const [selectedStageModel, setSelectedStageModel] = useState('Stage 3 (Ep 8)');
  const [selectedPilotModel, setSelectedPilotModel] = useState('Adaptive MOD');
  const [activeMetricTab, setActiveMetricTab] = useState('dice'); // 'dice' | 'hd95' | 'architecture'
  const [loading, setLoading] = useState(true);

  const { registerPageActionHandler } = useVoice();

  useEffect(() => {
    if (!registerPageActionHandler) return;
    const unregister = registerPageActionHandler((action) => {
      if (action.type === 'SET_MODEL_METRIC_TAB') {
        setActiveMetricTab(action.tab);
      }
    });
    return unregister;
  }, [registerPageActionHandler]);

  useEffect(() => {
    async function loadData() {
      try {
        const res = await fetchModelComparison();
        if (res.staged_curriculum_reports?.reports || res.active_model_verified_stats) {
          setStageBenchmarks(
            normalizeStageReports(res.staged_curriculum_reports?.reports, res.active_model_verified_stats)
          );
          if (res.active_model_verified_stats) {
            setStage3Stats(res.active_model_verified_stats);
          }
        }
        if (res.evaluation_metrics && Object.keys(res.evaluation_metrics).length > 0) {
          const merged = { ...FALLBACK_PILOT_BENCHMARK };
          Object.entries(res.evaluation_metrics).forEach(([mName, mMetrics]) => {
            if (merged[mName]) {
              const arch = res.architectures?.[mName];
              merged[mName] = {
                ...merged[mName],
                ...mMetrics,
                ...(arch?.parameters ? { parameters: arch.parameters } : {}),
                ...(arch?.distillation ? { distillation: arch.distillation } : {}),
              };
            }
          });
          setPilotBenchmarkData(merged);
        }
      } catch (err) {
        console.warn('Using verified Stage 3 & pilot fallback benchmark data:', err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const isStage3Scope = cohortScope === 'stage3';
  const benchmarkData = isStage3Scope ? stageBenchmarks : pilotBenchmarkData;
  const selectedModel = isStage3Scope ? selectedStageModel : selectedPilotModel;
  const setSelectedModel = isStage3Scope ? setSelectedStageModel : setSelectedPilotModel;
  const activeModelData = benchmarkData[selectedModel] || Object.values(benchmarkData)[0];
  const hd95UnitLabel = isStage3Scope ? 'voxels' : 'mm';

  const stage3Summary = stageBenchmarks['Stage 3 (Ep 8)'];
  const stage1Summary = stageBenchmarks['Stage 1'];
  const medianDice = stage3Stats?.validation_metrics?.median_patient_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.medianPatientDice;
  const highestDice = stage3Stats?.validation_metrics?.highest_individual_patient_dice ?? VERIFIED_STAGE3_PROGRESSION.stage3.highestPatientDice;

  return (
    <div className="max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6 text-[#111827]">
      {/* 1. RESEARCH BENCHMARK HEADER */}
      <section className="card-transparent rounded-xl p-6 relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#111111]/20 pb-5">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded bg-white/30 border border-[#111111]/30 text-[#103B5C] text-[10px] font-mono font-bold uppercase tracking-wider">
                {isStage3Scope ? 'Stage 3 Verified Benchmark' : 'Historical Pilot Ablation'}
              </span>
              <span className="text-[11px] font-mono text-[#25313D] font-bold">
                {isStage3Scope
                  ? `BraTS Cohort (1,141 Trained [1,151 Dev Pool] / ${VERIFIED_STAGE3_MODEL.validationPatients} Holdout Val • 0 Overlap)`
                  : 'BraTS 2021 Historical 50-Subject Experimental Subset'}
              </span>
            </div>
            <h1 className="text-2xl font-bold text-[#103B5C] tracking-tight">
              {isStage3Scope
                ? 'Adaptive Self-Distillation UNETR — Stage 3 (Epoch 8 Selected)'
                : 'Historical 50-Subject Pilot Architecture Ablation'}
            </h1>
            <p className="text-xs text-[#25313D]">
              {isStage3Scope
                ? 'Genuine Stage 1 → Stage 2 → Stage 3 progression across 100 holdout validation patients (neuro_resonence_final.pth • Research-Use-Only).'
                : 'Historical 10-epoch pilot study (40 train / 10 val) kept strictly separate from the deployed 100-patient Stage 3 model.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <div className="flex items-center gap-1 p-1 rounded-lg bg-white/20 border border-[#111111] text-xs font-mono">
              <button
                onClick={() => setCohortScope('stage3')}
                className={`px-2.5 py-1.5 rounded-md transition-all cursor-pointer font-bold ${
                  isStage3Scope
                    ? 'bg-[#103B5C] text-white shadow-xs'
                    : 'text-[#25313D] hover:text-[#103B5C]'
                }`}
              >
                Stage 3 (100 Cases)
              </button>
              <button
                onClick={() => setCohortScope('pilot')}
                className={`px-2.5 py-1.5 rounded-md transition-all cursor-pointer font-bold ${
                  !isStage3Scope
                    ? 'bg-[#103B5C] text-white shadow-xs'
                    : 'text-[#25313D] hover:text-[#103B5C]'
                }`}
              >
                Pilot Ablation (50)
              </button>
            </div>

            <button
              onClick={() => onNavigate && onNavigate('reports')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#399DBA] hover:bg-[#103B5C] border border-[#111111] text-white text-xs font-bold transition-all duration-250 shadow-sm cursor-pointer"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>Export Report</span>
            </button>
          </div>
        </div>

        {/* Highlight Card: Key Takeaways with Scientific Transparency */}
        {isStage3Scope ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-5 text-xs font-mono">
            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">Stage 3 Mean / Median Dice</span>
              <div className="text-lg font-bold text-[#103B5C]">
                {(stage3Summary.mean_dice * 100).toFixed(2)}% Mean ({(medianDice * 100).toFixed(2)}% Med)
              </div>
              <div className="text-[11px] text-[#25313D] font-sans">
                WT {(stage3Summary.WT_dice * 100).toFixed(2)}% • TC {(stage3Summary.TC_dice * 100).toFixed(2)}% (80.77% target-present) • ET {(stage3Summary.ET_dice * 100).toFixed(2)}% (78.22% target-present).
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">Finite Boundary Error (HD95)</span>
              <div className="text-lg font-bold text-[#103B5C]">
                {stage3Summary.mean_hd95.toFixed(2)} voxels (-{(stage1Summary.mean_hd95 - stage3Summary.mean_hd95).toFixed(2)} vs S1)
              </div>
              <div className="text-[11px] text-[#25313D] font-sans">
                Finite-only mean across 300 region evals ({stage3Summary.undefined_hd95} undefined: 1 TC, 3 ET false-positive/empty). Never coerced to 0.
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">100-Patient Score Envelope</span>
              <div className="text-lg font-bold text-[#103B5C]">
                47 Cases &ge; 90% ({(highestDice * 100).toFixed(2)}% Peak)
              </div>
              <div className="text-[11px] text-[#25313D] font-sans">
                Buckets: 47 (&ge;90%), 24 (80–90%), 7 (70–80%), 13 (50–70%), 9 (&lt;50%; Min {(VERIFIED_STAGE3_PROGRESSION.stage3.lowestPatientDice * 100).toFixed(2)}%).
              </div>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-5 text-xs font-mono">
            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">Pilot Enhancing Tumor</span>
              <div className="text-lg font-bold text-[#103B5C]">0.7454 Dice (+12.7%)</div>
              <div className="text-[11px] text-[#25313D] font-sans">
                50-subject pilot Online Tokenizer improved focal active core delineation over pilot baseline (0.6615).
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">Pilot Boundary HD95 (mm)</span>
              <div className="text-lg font-bold text-[#103B5C]">77.48 mm HD95 (-5.73mm)</div>
              <div className="text-[11px] text-[#25313D] font-sans">
                Historical 10-epoch pilot comparison in mm across the 50-subject experimental split (40 train / 10 val).
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-1">
              <span className="text-[10px] text-[#25313D] uppercase font-bold">Pilot Mean Dice Scope</span>
              <div className="text-lg font-bold text-[#103B5C]">68.87% Base vs 62.13% Adapt</div>
              <div className="text-[11px] text-[#25313D] font-sans">
                Superseded by Stage 3 Epoch 8 (81.30% Mean Dice on 100 holdout patients).
              </div>
            </div>
          </div>
        )}
      </section>

      {/* 2. MODEL SELECTOR & COMPARISON CARDS */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-mono uppercase tracking-wider text-[#103B5C] font-bold">
            {isStage3Scope
              ? 'Curriculum Progression Evaluated on 100 Holdout Patients (300 Model-Patient Evals)'
              : 'Historical 50-Subject Pilot Architectures Evaluated (5 Models)'}
          </h2>
          <span className="text-[11px] font-mono text-[#25313D] font-bold">Click card to inspect profile</span>
        </div>

        <div className={`grid grid-cols-1 ${isStage3Scope ? 'sm:grid-cols-3' : 'sm:grid-cols-2 lg:grid-cols-5'} gap-3`}>
          {Object.entries(benchmarkData).map(([mName, info]) => {
            const isSelected = selectedModel === mName;
            return (
              <button
                key={mName}
                onClick={() => setSelectedModel(mName)}
                className={`card-transparent-interactive p-3.5 rounded-xl text-left relative flex flex-col justify-between cursor-pointer ${
                  isSelected
                    ? 'bg-[rgba(226,247,242,0.85)] text-[#103B5C] font-bold ring-2 ring-[#399DBA]'
                    : ''
                }`}
              >
                {info.type === 'proposed' && (
                  <span className="absolute -top-2 right-3 px-1.5 py-0.2 rounded bg-[#103B5C] text-white text-[9px] font-mono font-bold uppercase tracking-wider shadow-xs border border-[#111111]/30">
                    {isStage3Scope ? 'Active Final' : 'Proposed'}
                  </span>
                )}
                {info.type === 'baseline' && (
                  <span className="absolute -top-2 right-3 px-1.5 py-0.2 rounded bg-white/70 border border-[#111111]/40 text-[#111827] text-[9px] font-mono font-bold uppercase tracking-wider shadow-xs">
                    {isStage3Scope ? 'Stage 1' : 'Baseline'}
                  </span>
                )}

                <div className="space-y-1">
                  <div className="text-xs font-bold text-[#103B5C] truncate">{mName}</div>
                  <div className="text-[10px] font-mono text-[#25313D] truncate">{info.distillation}</div>
                </div>

                <div className="mt-4 pt-2 border-t border-[#111111]/20 flex items-center justify-between font-mono text-xs">
                  <span className="text-[#25313D] text-[10px] font-bold">Mean Dice</span>
                  <span className="font-bold text-[#103B5C]">
                    {(info.mean_dice * 100).toFixed(2)}%
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* 3. BENCHMARK METRIC VISUALIZER (DICE & HD95 CHARTS) */}
      <section className="card-transparent p-5 sm:p-6 rounded-xl space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#111111]/20 pb-4">
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-[#103B5C]">Comparative Evaluation Breakdown</h3>
            <p className="text-xs text-[#25313D]">
              Quantitative metric comparison across Whole Tumor (WT), Tumor Core (TC), Enhancing Tumor (ET), and Mean scores.
            </p>
          </div>

          <div className="flex items-center gap-1.5 p-1 rounded-lg bg-white/20 border border-[#111111] text-xs font-mono">
            <button
              data-tab-id="dice"
              onClick={() => setActiveMetricTab('dice')}
              className={`px-3 py-1.5 rounded-md transition-all cursor-pointer font-bold ${
                activeMetricTab === 'dice'
                  ? 'bg-[#103B5C] text-white shadow-xs'
                  : 'text-[#25313D] hover:text-[#103B5C]'
              }`}
            >
              Dice Similarity
            </button>
            <button
              data-tab-id="hd95"
              onClick={() => setActiveMetricTab('hd95')}
              className={`px-3 py-1.5 rounded-md transition-all cursor-pointer font-bold ${
                activeMetricTab === 'hd95'
                  ? 'bg-[#103B5C] text-white shadow-xs'
                  : 'text-[#25313D] hover:text-[#103B5C]'
              }`}
            >
              HD95 ({hd95UnitLabel})
            </button>
            <button
              data-tab-id="architecture"
              onClick={() => setActiveMetricTab('architecture')}
              className={`px-3 py-1.5 rounded-md transition-all cursor-pointer font-bold ${
                activeMetricTab === 'architecture'
                  ? 'bg-[#103B5C] text-white shadow-xs'
                  : 'text-[#25313D] hover:text-[#103B5C]'
              }`}
            >
              Specs Matrix
            </button>
          </div>
        </div>

        {/* TAB 1: DICE SIMILARITY BAR VISUALIZER */}
        {activeMetricTab === 'dice' && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              {['mean_dice', 'WT_dice', 'TC_dice', 'ET_dice'].map((metricKey) => {
                const labelMap = {
                  mean_dice: 'Mean Dice (Overall)',
                  WT_dice: 'Whole Tumor (WT)',
                  TC_dice: 'Tumor Core (TC)',
                  ET_dice: 'Enhancing Tumor (ET)',
                };
                return (
                  <div key={metricKey} className="p-4 rounded-xl bg-white/20 border border-[#111111]/30 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-[#103B5C]">{labelMap[metricKey]}</span>
                      <span className="text-[10px] font-mono text-[#25313D] font-bold">Range: 0 - 1.0</span>
                    </div>

                    <div className="space-y-2.5">
                      {Object.entries(benchmarkData).map(([mName, info]) => {
                        const val = info[metricKey] || 0;
                        const pct = Math.round(val * 100);
                        const isSelected = selectedModel === mName;
                        return (
                          <div key={mName} className="space-y-1 text-xs font-mono">
                            <div className="flex justify-between text-[11px]">
                              <span className={isSelected ? 'text-[#103B5C] font-bold' : 'text-[#25313D]'}>
                                {mName}
                              </span>
                              <span className={isSelected ? 'text-[#103B5C] font-bold' : 'text-[#111827]'}>
                                {val.toFixed(4)}
                              </span>
                            </div>
                            <div className="w-full h-2 rounded-full bg-slate-200/80 overflow-hidden border border-[#111111]/20">
                              <div
                                className={`h-full rounded-full transition-all duration-500 ${
                                  isSelected
                                    ? 'bg-[#103B5C]'
                                    : 'bg-[#399DBA]'
                                }`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
            <p className="text-[11px] font-mono text-[#25313D] text-right font-bold">
              * Validation Dice reflects volumetric contour overlap, not clinical diagnostic accuracy.
            </p>
          </div>
        )}

        {/* TAB 2: HAUSDORFF DISTANCE VISUALIZER */}
        {activeMetricTab === 'hd95' && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              {['mean_hd95', 'WT_hd95', 'TC_hd95', 'ET_hd95'].map((metricKey) => {
                const labelMap = {
                  mean_hd95: `Mean HD95 (${hd95UnitLabel})`,
                  WT_hd95: 'WT Boundary HD95',
                  TC_hd95: 'TC Boundary HD95',
                  ET_hd95: 'ET Boundary HD95',
                };
                return (
                  <div key={metricKey} className="p-4 rounded-xl bg-[#F8FCFB] border border-[#98D9CE]/60 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-[#103B5C]">{labelMap[metricKey]}</span>
                      <span className="text-[10px] font-mono text-[#103B5C] font-bold">Lower is better</span>
                    </div>

                    <div className="space-y-2.5">
                      {Object.entries(benchmarkData).map(([mName, info]) => {
                        const val = info[metricKey] ?? 0;
                        const maxScale = isStage3Scope ? 50 : 100;
                        const barWidth = Math.max(10, Math.min(100, Math.round(((maxScale - val) / maxScale) * 100)));
                        const isSelected = selectedModel === mName;
                        return (
                          <div key={mName} className="space-y-1 text-xs font-mono">
                            <div className="flex justify-between text-[11px]">
                              <span className={isSelected ? 'text-[#103B5C] font-bold' : 'text-[#475569]'}>
                                {mName}
                              </span>
                              <span className={isSelected ? 'text-[#103B5C] font-bold' : 'text-[#111827]'}>
                                {val.toFixed(2)} {hd95UnitLabel}
                              </span>
                            </div>
                            <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden border border-slate-200">
                              <div
                                className={`h-full rounded-full transition-all duration-500 ${
                                  isSelected
                                    ? 'bg-[#103B5C]'
                                    : 'bg-[#399DBA]'
                                }`}
                                style={{ width: `${barWidth}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
            <p className="text-[11px] font-mono text-[#64748B] text-right font-bold">
              {isStage3Scope
                ? '* Stage 3 HD95 is computed over finite regions only (4 / 300 undefined false-positive/empty regions excluded, never coerced to 0).'
                : '* Lower 95th Percentile Hausdorff Distance (HD95) indicates tighter boundary agreement.'}
            </p>
          </div>
        )}

        {/* TAB 3: SPECIFICATIONS COMPARISON MATRIX */}
        {activeMetricTab === 'architecture' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono border-collapse">
              <thead>
                <tr className="border-b border-[#98D9CE]/60 text-[#64748B] uppercase text-[10px] tracking-wider font-bold">
                  <th className="py-2.5 px-3">Architecture / Stage</th>
                  <th className="py-2.5 px-3">State Elements / Params</th>
                  <th className="py-2.5 px-3">{isStage3Scope ? 'Size' : 'GFLOPs'}</th>
                  <th className="py-2.5 px-3">Distillation Mechanism</th>
                  <th className="py-2.5 px-3">Loss / Selection</th>
                  <th className="py-2.5 px-3">Checkpoint</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#98D9CE]/40">
                {Object.entries(benchmarkData).map(([mName, info]) => {
                  const isSelected = selectedModel === mName;
                  return (
                    <tr
                      key={mName}
                      onClick={() => setSelectedModel(mName)}
                      className={`cursor-pointer transition-colors ${
                        isSelected
                          ? 'bg-[#EBF8F6] text-[#103B5C] font-bold border-l-4 border-[#399DBA]'
                          : 'hover:bg-[#F8FCFB] text-[#475569]'
                      }`}
                    >
                      <td className="py-3 px-3 flex items-center gap-2">
                        <span className={`w-2 h-2 rounded-full ${isSelected ? 'bg-[#103B5C]' : 'bg-slate-300'}`} />
                        <span className="font-bold text-[#103B5C]">{mName}</span>
                      </td>
                      <td className="py-3 px-3 text-[#111827] font-bold">{info.parameters}</td>
                      <td className="py-3 px-3 text-[#103B5C] font-bold">
                        {isStage3Scope ? `${info.sizeMib.toFixed(2)} MiB` : info.gflops}
                      </td>
                      <td className="py-3 px-3 text-[#103B5C] font-bold">{info.distillation}</td>
                      <td className="py-3 px-3 text-[#103B5C] truncate max-w-xs">{info.loss_formulation}</td>
                      <td className="py-3 px-3 text-[11px] text-[#64748B] font-mono truncate max-w-xs">{info.checkpoint}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 4. ACTIVE MODEL DEEP-DIVE & MATHEMATICAL FORMULATION */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Selected Model Architectural Card */}
        <div className="card-transparent p-5 sm:p-6 rounded-xl space-y-4">
          <div className="flex items-center justify-between border-b border-[#111111]/20 pb-3">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#103B5C]" />
              <h3 className="text-sm font-bold text-[#103B5C]">
                Detailed Profile: {selectedModel}
              </h3>
            </div>
            <span className="px-2 py-0.5 rounded bg-white/30 border border-[#111111]/30 text-[10px] font-mono text-[#103B5C] font-bold">
              Checkpoint: {activeModelData.checkpoint?.split('/').pop()}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs font-mono">
            <div className="p-3 rounded-lg bg-white/20 border border-[#111111]/30">
              <span className="text-[10px] text-[#25313D] uppercase font-bold block">Mean Dice</span>
              <div className="text-base font-bold text-[#103B5C]">{(activeModelData.mean_dice * 100).toFixed(2)}%</div>
            </div>
            <div className="p-3 rounded-lg bg-white/20 border border-[#111111]/30">
              <span className="text-[10px] text-[#25313D] uppercase font-bold block">Mean HD95</span>
              <div className="text-base font-bold text-[#103B5C]">{activeModelData.mean_hd95?.toFixed(2)} {hd95UnitLabel}</div>
            </div>
            <div className="p-3 rounded-lg bg-white/20 border border-[#111111]/30">
              <span className="text-[10px] text-[#25313D] uppercase font-bold block">State Elements</span>
              <div className="text-sm font-bold text-[#111827]">{activeModelData.parameters}</div>
            </div>
            <div className="p-3 rounded-lg bg-white/20 border border-[#111111]/30">
              <span className="text-[10px] text-[#25313D] uppercase font-bold block">
                {isStage3Scope ? 'Checkpoint Footprint' : 'Inference FLOPs'}
              </span>
              <div className="text-sm font-bold text-[#103B5C]">
                {isStage3Scope ? `${VERIFIED_STAGE3_MODEL.modelSizeMiB.toFixed(2)} MiB (${VERIFIED_STAGE3_MODEL.stateTensors} tensors)` : `${activeModelData.gflops} GFLOPs`}
              </div>
            </div>
          </div>

          <div className="p-3.5 rounded-lg bg-white/20 border border-[#111111]/30 space-y-2 text-xs font-mono">
            <div className="text-[#103B5C] text-[11px] uppercase font-bold">Active Objective &amp; Cohort Scope</div>
            <code className="text-[#103B5C] font-bold block text-[11px] bg-white/40 p-2.5 rounded border border-[#111111]/25 overflow-x-auto">
              {activeModelData.loss_formulation}
            </code>
          </div>
        </div>

        {/* Academic Methodology & Viva Reference */}
        <div className="card-transparent p-5 sm:p-6 rounded-xl space-y-4">
          <div className="flex items-center gap-2 border-b border-[#111111]/20 pb-3">
            <Sparkles className="w-4 h-4 text-[#103B5C]" />
            <h3 className="text-sm font-bold text-[#103B5C]">
              Stage 3 Holdout Distribution &amp; Governance
            </h3>
          </div>

          <div className="space-y-3 text-xs text-[#25313D] leading-relaxed font-sans">
            <p>
              Trained with <strong className="text-[#103B5C]">Adaptive Self-Distillation (Stage 1 &rarr; Stage 2 &rarr; Stage 3)</strong> across{' '}
              <strong>1,141 directly trained unique patients</strong> (1,151 total development cohort) and verified on <strong>100 zero-overlap holdout patients</strong> (+30 additional epochs; Epoch 8 selected for optimal generalization).
            </p>
            <div className="grid grid-cols-5 gap-1.5 text-center font-mono text-[10px]">
              {VERIFIED_STAGE3_DISTRIBUTION.map((b) => (
                <div key={b.bucket} className="p-2 rounded bg-white/30 border border-[#111111]/25">
                  <div className="font-bold text-[#103B5C] text-xs">{b.count}</div>
                  <div className="text-[#25313D] font-bold">{b.bucket}</div>
                </div>
              ))}
            </div>
            <div className="p-3 rounded-lg bg-white/30 border border-[#111111]/30 font-mono text-[11px] text-[#103B5C] font-bold">
              L_total = L_DiceCE + &lambda;_ot(t) &times; L_OnlineTokenizer + &lambda;_dp(t) &times; L_DensePredictor
            </div>
            <ul className="list-disc list-inside space-y-1 font-mono text-[11px] text-[#111827] font-bold">
              <li>Status: <strong className="text-[#103B5C]">Research-Use-Only</strong> (Independent test set pending).</li>
              <li>Target-present Dice (S3): WT 88.07% &bull; TC 80.77% &bull; ET 78.22%.</li>
              <li>Validation Dice measures spatial overlap and is NOT clinical diagnostic accuracy.</li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
