"""Close-up ground detail: four tileable grey textures packed in one RGBA PNG, for the last ~50 m in front of the
camera where even the 0.24 m photo blurs. Each channel is a brightness pattern around 0.5 (multiply the photo by
2 * value), so the photo keeps its colours and the pattern only adds grain at the right scale.

R = rock (fractured, cracks)   G = scree / gravel (stones)   B = grass / alpine meadow (blades)   A = snow / firn
Procedural, no licence. One repeat = TILE_M metres on the ground (see terrain/public/data/detail/README.md).
Run:  uv run --python 3.12 --with numpy --with pillow data/build_ground_detail.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "terrain" / "public" / "data" / "detail" / "ground_detail.png"
N = 1024
rng = np.random.default_rng(42)


def periodic_noise(cells):
    """Smooth value noise that tiles: a random grid of cells x cells, upsampled with wrap-around (bicubic via FFT)."""
    g = rng.standard_normal((cells, cells))
    f = np.fft.fft2(g)
    pad = np.zeros((N, N), complex)
    h = cells // 2
    pad[:h, :h], pad[:h, -h:], pad[-h:, :h], pad[-h:, -h:] = f[:h, :h], f[:h, -h:], f[-h:, :h], f[-h:, -h:]
    out = np.real(np.fft.ifft2(pad))
    return (out - out.mean()) / out.std()


def fbm(base, octaves, gain=0.5):
    total, amp = np.zeros((N, N)), 1.0
    for o in range(octaves):
        total += amp * periodic_noise(min(base * 2**o, N // 2))
        amp *= gain
    return total / total.std()


def voronoi(points):
    """Distance to the nearest and second-nearest feature point, tiled (wrap-around)."""
    pts = rng.random((points, 2)) * N
    pts = np.concatenate([pts + [dx * N, dy * N] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    d1 = np.full((N, N), 1e9, np.float32)
    d2 = np.full((N, N), 1e9, np.float32)
    for px, py in pts:
        d = np.hypot(xx - px, yy - py)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = np.minimum(d1, d)
    return d1, d2


def norm(a, contrast):
    a = (a - a.mean()) / a.std()
    return np.clip(0.5 + a * contrast, 0, 1)


def main():
    # Rock: blocky fractures (Voronoi cell edges) over layered fbm.
    d1, d2 = voronoi(70)
    cracks = np.clip((d2 - d1) / 6, 0, 1)  # 0 on a crack line
    rock = fbm(8, 6, 0.55) * 0.8 + (cracks - 1) * 1.6 + periodic_noise(256) * 0.3
    # Scree: rounded stones with darker gaps.
    s1, s2 = voronoi(900)
    stones = np.clip((s2 - s1) / 5, 0, 1) ** 0.6
    scree = stones * 1.2 + fbm(32, 4) * 0.35 + periodic_noise(512) * 0.25
    # Grass: fine streaks (noise stretched along one axis, two directions mixed) and clumps.
    streak = periodic_noise(512)
    streak = 0.5 * (np.roll(streak, 3, 0) + streak) + 0.5 * np.roll(streak.T, 5, 1)
    grass = streak * 0.9 + fbm(16, 3) * 0.6
    # Snow: soft wind ripples and a little sparkle.
    yy = np.mgrid[0:N, 0:N][0]
    ripples = np.sin(2 * np.pi * (yy / N * 24 + fbm(4, 3) * 0.6))
    snow = fbm(8, 4) * 0.6 + ripples * 0.35 + (rng.random((N, N)) > 0.997) * 2.5
    rgba = np.stack([norm(rock, 0.16), norm(scree, 0.17), norm(grass, 0.14), norm(snow, 0.08)], -1)
    Image.fromarray(np.round(rgba * 255).astype(np.uint8), "RGBA").save(OUT, optimize=True)
    print("wrote", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
