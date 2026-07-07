import runpy
import sys
from pathlib import Path

import numpy as np

sys.modules.setdefault('numpy._core', np.core)
for _name in ('multiarray', 'numeric', 'umath', '_multiarray_umath'):
    if hasattr(np.core, _name):
        sys.modules.setdefault('numpy._core.' + _name, getattr(np.core, _name))

_mv2d_root = Path(r'/home/jasongao/Study/CalibGuard/external/MV2D')
sys.path.insert(0, str(_mv2d_root))
sys.argv = [str(_mv2d_root / 'tools' / 'test.py')] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
