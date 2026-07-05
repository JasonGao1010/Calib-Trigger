#!/usr/bin/env python3
"""Generate per-box labels using BEVCalib T^b predictions + BEVFusion inference.

For each sample:
1. Load BEVFusion T^0 cache (from Det smoke)
2. Run BEVFusion under T^b (using BEVCalib prediction)
3. Compare per-box matched pairs → label (beneficial/harmful/no-effect/unknown)
"""

from __future__ import annotations

import copy, csv, json, os, pickle, sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon, binomtest

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labelgen"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CALIBGUARD = Path("/home/jasongao/Study/CalibGuard")
DATA = Path("/home/jasongao/Data/CalibGuard")
OPENPCDET = CALIBGUARD / "external" / "OpenPCDet"
OPENPCDET_TOOLS = OPENPCDET / "tools"
CFG = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
TRAIN_PKL = DATA / "nuscenes/nuscenes_infos_10sweeps_train.pkl"
VAL_PKL = DATA / "nuscenes/nuscenes_infos_10sweeps_val.pkl"
LABELGEN_OUT = ROOT / "out/labelgen/calib_results.jsonl"
SMOKE_PRED = ROOT / "out/det/smoke_pred.parquet"
N_SAMPLES = 200
TB_INFO_NAME = "calibneed_perbox_Tb.pkl"
ALLOW_LEGACY_PERBOX = os.environ.get("CALIBNEED_ALLOW_LEGACY_PERBOX") == "1"


def load_infos():
    d = {}
    for p in (TRAIN_PKL, VAL_PKL):
        if p.exists():
            for x in pickle.loads(p.read_bytes()):
                if isinstance(x, dict) and "token" in x:
                    d[x["token"]] = x
    return d


def set_lidar_to_camera(info, l2c):
    """Patch info dict with new lidar_to_camera matrix."""
    patched = copy.deepcopy(info)
    cam = patched["cams"]["CAM_FRONT"]
    r = l2c[:3, :3]
    t = l2c[:3, 3]
    s2l_r = np.linalg.inv(r)
    s2l_t = (-t.reshape(1, 3) @ np.linalg.inv(r.T)).reshape(3)
    cam["sensor2lidar_rotation"] = s2l_r.astype(np.float64)
    cam["sensor2lidar_translation"] = s2l_t.astype(np.float64)
    return patched


def match_boxes(gt_boxes, gt_names, pred_boxes, pred_names, pred_scores, match_dist=2.0):
    """Match pred→GT. Return [(gt_idx, ate, iou), ...], missed_gt_indices."""
    matched = set()
    results = []
    order = np.argsort(-pred_scores) if len(pred_scores) else np.array([], dtype=int)
    for pi in order:
        same = np.flatnonzero(gt_names == pred_names[pi])
        cands = [int(i) for i in same if i not in matched]
        if not cands:
            continue
        dists = np.linalg.norm(gt_boxes[cands, :2] - pred_boxes[pi, :2], axis=1)
        best = int(np.argmin(dists))
        if float(dists[best]) <= match_dist:
            gi = cands[best]
            matched.add(gi)
            ate = float(np.linalg.norm(gt_boxes[gi, :3] - pred_boxes[pi, :3]))
            xa,ya,wa,la = gt_boxes[gi,0],gt_boxes[gi,1],gt_boxes[gi,3],gt_boxes[gi,4]
            xb,yb,wb,lb = pred_boxes[pi,0],pred_boxes[pi,1],pred_boxes[pi,3],pred_boxes[pi,4]
            inter = max(0, min(xa+wa/2,xb+wb/2)-max(xa-wa/2,xb-wb/2)) * max(0, min(ya+la/2,yb+lb/2)-max(ya-la/2,yb-lb/2))
            area_a, area_b = wa*la, wb*lb
            iou = float(inter/(area_a+area_b-inter)) if (area_a+area_b-inter)>0 else 0.0
            results.append({"gt_idx": gi, "ate": ate, "iou": iou})
    missed = [i for i in range(len(gt_boxes)) if i not in matched]
    return results, missed


def generate_label(t0_matches, t0_missed, tb_matches, tb_missed, n_gt):
    t0m = {m["gt_idx"]: m for m in t0_matches}
    tbm = {m["gt_idx"]: m for m in tb_matches}
    common = sorted(set(t0m) & set(tbm))
    npair = len(common)
    if npair < 5:
        return {"label": "U", "confidence": 0.0, "n_paired": npair, "reason": "too_few"}

    t0a = np.array([t0m[g]["ate"] for g in common])
    tba = np.array([tbm[g]["ate"] for g in common])
    t0i = np.array([t0m[g]["iou"] for g in common])
    tbi = np.array([tbm[g]["iou"] for g in common])
    try:
        _, ap = wilcoxon(t0a, tba, alternative='greater')
        _, ip = wilcoxon(tbi, t0i, alternative='greater')
    except ValueError:
        return {"label": "U", "confidence": 0.0, "n_paired": npair, "reason": "wilcoxon"}
    t0ms = set(t0_missed); tbms = set(tb_missed)
    o0, ob = len(t0ms-tbms), len(tbms-t0ms)
    mp = binomtest(ob, o0+ob, p=0.5).pvalue if (o0+ob)>0 else 1.0

    ni = (ap<0.05 and np.median(t0a)>np.median(tba)) + (ip<0.05 and np.median(tbi)>np.median(t0i)) + (mp<0.05 and ob<o0)
    nw = (ap<0.05 and np.median(t0a)<np.median(tba)) + (ip<0.05 and np.median(tbi)<np.median(t0i)) + (mp<0.05 and ob>o0)
    ns = (ap<0.05)+(ip<0.05)+(mp<0.05)
    eff = (np.sum(t0a>tba)-np.sum(t0a<tba))/(npair*npair) if npair>0 else 0

    if ni>=2 and nw==0: return {"label":"+","confidence":ns/3,"n_paired":npair,"ate_p":ap,"iou_p":ip,"miss_p":mp,"effect":eff}
    elif nw>=2 and ni==0: return {"label":"-","confidence":ns/3,"n_paired":npair,"ate_p":ap,"iou_p":ip,"miss_p":mp,"effect":eff}
    elif ns<=1 and abs(eff)<0.1: return {"label":"0","confidence":ns/3,"n_paired":npair,"ate_p":ap,"iou_p":ip,"miss_p":mp,"effect":eff}
    else: return {"label":"U","confidence":0.0,"n_paired":npair,"ate_p":ap,"iou_p":ip,"miss_p":mp,"effect":eff}


def main():
    if not ALLOW_LEGACY_PERBOX:
        report = {
            "schema_version": "calibneed.perbox.v1",
            "protocol_status": "blocked",
            "v1_8_compliant": False,
            "blockers": [
                "Upstream Tb cache is blocked because BEVCalib forward uses gt_T_to_camera in the returned prediction path.",
                "This legacy script uses score-greedy center-distance matching rather than class + 3D IoU >= 0.3 + Hungarian matching.",
                "Existing outputs therefore cannot enter Obs/Gate."
            ],
            "next_action": "Implement strict 3D IoU/Hungarian matching after a leakage-free backend Tb path exists."
        }
        (OUT_DIR/"perbox_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        raise SystemExit("Blocked: legacy per-box LabelGen is not v1.8 compliant.")

    print("Loading data...")
    infos = load_infos()
    smoke_df = pd.read_parquet(SMOKE_PRED)
    smoke_tokens = set(smoke_df["sample_token"])

    # Load LabelGen T^b predictions
    tb_preds = {}
    with LABELGEN_OUT.open() as f:
        for line in f:
            r = json.loads(line)
            tb_preds[r["sample_token"]] = r
    print(f"Loaded {len(tb_preds)} T^b predictions")

    # Pick 200 samples that have both T^0 cache and T^b predictions
    common = sorted(set(tb_preds) & smoke_tokens)[:N_SAMPLES]
    print(f"Processing {len(common)} samples with both T^0 and T^b data")

    # Build T^b info pkls
    tb_infos = []
    for token in common:
        pred = tb_preds[token]
        info = infos.get(token)
        if info is None:
            continue
        Tb = np.array(pred["Tb_lidar_to_camera"], dtype=np.float64).reshape(4,4)
        tb_info = set_lidar_to_camera(info, Tb)
        tb_info["calibneed_token"] = token
        tb_infos.append(tb_info)

    info_path = DATA / "nuscenes" / TB_INFO_NAME
    info_path.write_bytes(pickle.dumps(tb_infos))
    print(f"Wrote {len(tb_infos)} T^b infos")

    # Run BEVFusion under T^b
    sys.path.insert(0, str(OPENPCDET))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu
    import logging
    logging.basicConfig(level=logging.WARNING)
    logger = logging.getLogger("perbox")

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG), cfg)
    finally:
        os.chdir(old_cwd)
    cfg.DATA_CONFIG.DATA_PATH = str(OPENPCDET / "data" / "nuscenes")
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [TB_INFO_NAME]
    cfg.DATA_CONFIG.DATA_PROCESSOR[1].SHUFFLE_ENABLED["test"] = False
    if hasattr(cfg.MODEL, "IMAGE_BACKBONE"):
        cfg.MODEL.IMAGE_BACKBONE.INIT_CFG.checkpoint = str(SWINT)

    dataset, loader, _ = build_dataloader(
        dataset_cfg=cfg.DATA_CONFIG, class_names=cfg.CLASS_NAMES,
        batch_size=1, dist=False, workers=0, logger=logger, training=False,
    )
    model = build_network(model_cfg=cfg.MODEL, num_class=len(cfg.CLASS_NAMES), dataset=dataset)
    model.load_params_from_file(filename=str(CKPT), logger=logger, to_cpu=False)
    model.cuda()
    model.eval()

    import torch
    tb_annos = []
    with torch.no_grad():
        for batch_dict in loader:
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            tb_annos.extend(dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES))

    print(f"T^b inference done: {len(tb_annos)} predictions")

    # Generate per-box labels
    labels = []
    for idx, (token, anno) in enumerate(zip(common[:len(tb_annos)], tb_annos)):
        info = infos.get(token)
        if info is None:
            continue
        gt_boxes = np.array(info.get("gt_boxes", []), dtype=np.float64)
        gt_names = np.array(info.get("gt_names", []))
        n_gt = len(gt_boxes)

        # T^0 from smoke cache
        t0_rows = smoke_df[smoke_df["sample_token"] == token]
        if len(t0_rows) == 0:
            continue
        t0 = t0_rows.iloc[0]
        t0b = np.stack(t0["boxes_lidar"].tolist()) if len(t0["boxes_lidar"])>0 else np.zeros((0,9))
        t0n = np.array(list(t0["class_names"]))
        t0s = np.array(list(t0["scores"]), dtype=np.float64)

        # T^b from inference
        tbb = np.array(anno.get("boxes_lidar", []), dtype=np.float64)
        tbn = np.array(anno.get("name", []))
        tbs = np.array(anno.get("score", []), dtype=np.float64)

        t0m, t0miss = match_boxes(gt_boxes, gt_names, t0b, t0n, t0s)
        tbm, tbmiss = match_boxes(gt_boxes, gt_names, tbb, tbn, tbs)
        lbl = generate_label(t0m, t0miss, tbm, tbmiss, n_gt)
        lbl["sample_token"] = token
        pred = tb_preds.get(token, {})
        lbl["level"] = pred.get("level", "?")
        labels.append(lbl)

    ldf = pd.DataFrame(labels)
    ldf.to_csv(OUT_DIR / "perbox_labels.csv", index=False)

    dist = ldf["label"].value_counts().to_dict()
    print(f"\nLabel distribution: {dist}")
    by_lvl = ldf.groupby("level")["label"].value_counts().unstack(fill_value=0)
    for lvl in ["nominal","mild","medium","severe"]:
        if lvl in by_lvl.index:
            print(f"  {lvl}: {by_lvl.loc[lvl].to_dict()}")

    report = {"schema_version":"calibneed.perbox.v1","n":len(labels),"dist":{str(k):int(v) for k,v in dist.items()}}
    (OUT_DIR/"perbox_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(f"\nDone. Labels → out/labelgen/perbox_labels.csv")


if __name__ == "__main__":
    main()
