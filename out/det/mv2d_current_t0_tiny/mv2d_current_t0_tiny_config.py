_base_ = ['/home/jasongao/Study/CalibGuard/external/MV2D/configs/mv2d/exp/mv2d_r50_frcnn_two_frames_1408x512_ep72.py']

import sys
import numpy as np
sys.modules.setdefault('numpy._core', np.core)
sys.modules.setdefault('numpy._core.multiarray', np.core.multiarray)
sys.modules.setdefault('numpy._core.numeric', np.core.numeric)

data_root = '/home/jasongao/Data/CalibGuard/nuscenes/'
data = dict(
    samples_per_gpu=1,
    workers_per_gpu=0,
    test_dataloader=dict(samples_per_gpu=1, workers_per_gpu=0, shuffle=False),
    train=dict(ann_file=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_infos.pkl', ann_file_2d=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_mono3d.coco.json', load_separate=False, test_mode=True),
    val=dict(ann_file=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_infos.pkl', ann_file_2d=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_mono3d.coco.json', load_separate=False, test_mode=True),
    test=dict(ann_file=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_infos.pkl', ann_file_2d=r'/home/jasongao/Study/CalibNeed/out/det/mv2d_current_t0_tiny/mv2d_current_t0_tiny_mono3d.coco.json', load_separate=False, test_mode=True),)
gpu_ids = [0]
load_from = None
resume_from = None
