import os, sys
import numpy as np
from PIL import Image
d = sys.argv[1]; os.makedirs(d, exist_ok=True)
rng = np.random.default_rng(1)
for i in range(6):
    y, x = np.mgrid[0:1600, 0:2400]
    base = (np.sin(x / (90 + 20 * i)) + np.cos(y / 70)) * 0.25 + 0.5
    img = np.stack([0.85 - 0.5 * base, 0.6 - 0.4 * base, 0.4 - 0.3 * base], -1) + rng.normal(0, 0.01, (1600, 2400, 3))
    Image.fromarray((np.clip(img, 0, 1) * 65535).astype(np.uint16)[..., 0]).save(os.path.join(d, f"scan_{i:02d}.tif"))
