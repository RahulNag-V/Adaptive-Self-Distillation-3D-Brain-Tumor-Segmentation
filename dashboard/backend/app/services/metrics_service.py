"""
Metrics service reusing existing project BraTS evaluation logic.
Computes case-specific volumetric measurements (WT, TC, ET) and
evaluates Dice / HD95 if ground truth is supplied.
"""
from typing import Dict, Optional, Any, Tuple
import numpy as np
import torch
from src.evaluation.metrics import calculate_brats_metrics


class MetricsService:
    @staticmethod
    def compute_volumetrics(
        prediction_tensor: torch.Tensor,
        voxel_spacing: Tuple[float, float, float]
    ) -> Dict[str, Any]:
        """
        Calculates voxel counts and volumetric measurements (mm³ and cm³) for:
        - WT: labels {1, 2, 3, 4}
        - TC: labels {1, 3, 4}
        - ET: labels {3, 4} (supports both model-internal label 3 and native BraTS label 4)
        """
        # Ensure single integer label map (can be 3D [H, W, D] or 4D [1, H, W, D])
        if prediction_tensor.ndim == 4:
            pred_map = prediction_tensor[0]
        else:
            pred_map = prediction_tensor

        voxel_vol_mm3 = float(voxel_spacing[0] * voxel_spacing[1] * voxel_spacing[2])

        wt_mask = (pred_map == 1) | (pred_map == 2) | (pred_map == 3) | (pred_map == 4)
        tc_mask = (pred_map == 1) | (pred_map == 3) | (pred_map == 4)
        et_mask = (pred_map == 3) | (pred_map == 4)

        wt_voxels = int(torch.sum(wt_mask).item())
        tc_voxels = int(torch.sum(tc_mask).item())
        et_voxels = int(torch.sum(et_mask).item())

        regions = {
            "WT": {
                "voxel_count": wt_voxels,
                "volume_mm3": round(wt_voxels * voxel_vol_mm3, 2),
                "volume_cm3": round((wt_voxels * voxel_vol_mm3) / 1000.0, 3),
            },
            "TC": {
                "voxel_count": tc_voxels,
                "volume_mm3": round(tc_voxels * voxel_vol_mm3, 2),
                "volume_cm3": round((tc_voxels * voxel_vol_mm3) / 1000.0, 3),
            },
            "ET": {
                "voxel_count": et_voxels,
                "volume_mm3": round(et_voxels * voxel_vol_mm3, 2),
                "volume_cm3": round((et_voxels * voxel_vol_mm3) / 1000.0, 3),
            }
        }

        # Overall tumor voxels is equal to Whole Tumor (WT)
        return {
            "tumor_voxels": wt_voxels,
            "tumor_volume_mm3": round(wt_voxels * voxel_vol_mm3, 2),
            "tumor_volume_cm3": round((wt_voxels * voxel_vol_mm3) / 1000.0, 3),
            "regions": regions
        }

    @staticmethod
    def evaluate_ground_truth(
        prediction_tensor: torch.Tensor,
        target_tensor: Optional[torch.Tensor],
        return_status: bool = False,
    ) -> Any:
        """
        Calculates WT, TC, ET Dice and HD95 using the existing calculate_brats_metrics.
        Returns None if target_tensor is None.
        """
        if target_tensor is None:
            return None

        # Ensure batch dimension [1, 1, H, W, D]
        p = prediction_tensor
        t = target_tensor
        if p.ndim == 3:
            p = p.unsqueeze(0).unsqueeze(0)
        elif p.ndim == 4:
            p = p.unsqueeze(0)

        if t.ndim == 3:
            t = t.unsqueeze(0).unsqueeze(0)
        elif t.ndim == 4:
            t = t.unsqueeze(0)

        from monai.metrics import compute_hausdorff_distance

        # Ensure [B, 1, H, W, D] shape for binary region masks
        p_t = p.unsqueeze(0).unsqueeze(0) if p.ndim == 3 else (p.unsqueeze(1) if p.ndim == 4 else p)
        t_t = t.unsqueeze(0).unsqueeze(0) if t.ndim == 3 else (t.unsqueeze(1) if t.ndim == 4 else t)

        pred_regions = {
            "WT": (p_t == 1) | (p_t == 2) | (p_t == 3) | (p_t == 4),
            "TC": (p_t == 1) | (p_t == 3) | (p_t == 4),
            "ET": (p_t == 3) | (p_t == 4),
        }
        target_regions = {
            "WT": (t_t == 1) | (t_t == 2) | (t_t == 3) | (t_t == 4),
            "TC": (t_t == 1) | (t_t == 3) | (t_t == 4),
            "ET": (t_t == 3) | (t_t == 4),
        }

        region_dice: Dict[str, float] = {}
        region_hd95: Dict[str, Optional[float]] = {}
        region_statuses: Dict[str, str] = {}

        for region in ("WT", "TC", "ET"):
            pm = pred_regions[region]
            gm = target_regions[region]
            p_sum = int(pm.sum().item())
            g_sum = int(gm.sum().item())

            if p_sum == 0 and g_sum == 0:
                # Both masks empty: clinically absent & correctly omitted -> Dice=1.0, HD95=0.0
                region_dice[region] = 1.0
                region_hd95[region] = 0.0
                region_statuses[region] = "both_empty"
            elif p_sum == 0:
                region_dice[region] = 0.0
                region_hd95[region] = None
                region_statuses[region] = "missing_prediction"
            elif g_sum == 0:
                region_dice[region] = 0.0
                region_hd95[region] = None
                region_statuses[region] = "false_positive"
            else:
                inter = float((pm & gm).sum().item())
                region_dice[region] = (2.0 * inter) / float(p_sum + g_sum)
                try:
                    hd_tensor = compute_hausdorff_distance(
                        y_pred=pm.float(),
                        y=gm.float(),
                        include_background=True,
                        percentile=95.0,
                    )
                    hd_val = float(hd_tensor.item())
                    if np.isfinite(hd_val):
                        region_hd95[region] = hd_val
                        region_statuses[region] = "valid"
                    else:
                        region_hd95[region] = None
                        region_statuses[region] = "undefined"
                except Exception:
                    region_hd95[region] = None
                    region_statuses[region] = "undefined"

        wt_d = region_dice["WT"]
        tc_d = region_dice["TC"]
        et_d = region_dice["ET"]
        mean_d = float(np.mean([wt_d, tc_d, et_d]))

        wt_h = region_hd95["WT"]
        tc_h = region_hd95["TC"]
        et_h = region_hd95["ET"]

        valid_hds = [h for h in [wt_h, tc_h, et_h] if h is not None]
        mean_h = float(np.mean(valid_hds)) if valid_hds else None

        metrics_dict = {
            "WT_dice": round(wt_d, 4),
            "TC_dice": round(tc_d, 4),
            "ET_dice": round(et_d, 4),
            "mean_dice": round(mean_d, 4),
            "WT_hd95": round(wt_h, 4) if wt_h is not None else None,
            "TC_hd95": round(tc_h, 4) if tc_h is not None else None,
            "ET_hd95": round(et_h, 4) if et_h is not None else None,
            "mean_hd95": round(mean_h, 4) if mean_h is not None else None,
            "hd95_units": "voxels",
        }
        if return_status:
            return metrics_dict, region_statuses
        return metrics_dict

    @staticmethod
    def evaluate_ground_truth_with_status(
        prediction_tensor: torch.Tensor,
        target_tensor: Optional[torch.Tensor],
    ) -> tuple[Optional[Dict[str, Any]], Dict[str, str]]:
        """Returns (metrics_dict, region_statuses) using the verified empty-mask policy."""
        if target_tensor is None:
            return None, {}
        res = MetricsService.evaluate_ground_truth(
            prediction_tensor, target_tensor, return_status=True
        )
        if res is None:
            return None, {}
        return res
