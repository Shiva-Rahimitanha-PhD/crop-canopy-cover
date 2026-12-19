"""Make a SYNTHETIC drone image of a row-crop field trial, with known canopy cover.

This is simulated data, not a real field. It lets the canopy-cover method be
checked against a true answer, and the repository runs without a download.
Run the same steps on a real orthomosaic, for example from the public
drone dataset (see README).

Writes data/synthetic_trial.tif and data/synthetic_plots.geojson.
"""
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

from canopy_cover import plot_grid

PIXEL = 0.02           # 2 cm ground sampling distance
N_ROWS, N_COLS = 4, 6  # plots
PLOT_W, PLOT_H, GAP = 3.0, 4.5, 1.0  # metres
ROW_SPACING = 0.75     # metres between crop rows
PLANT_SPACING = 0.30   # metres between plants in a row
ORIGIN = (500_000.0, 5_800_000.0)  # an arbitrary point in UTM zone 30N
CRS = "EPSG:32630"


def make(out_dir="data", seed=1):
    rng = np.random.default_rng(seed)
    width = N_COLS * (PLOT_W + GAP) + GAP
    height = N_ROWS * (PLOT_H + GAP) + GAP
    cols, rows = int(width / PIXEL), int(height / PIXEL)
    x0, y0 = ORIGIN
    transform = from_origin(x0, y0, PIXEL, PIXEL)

    # pixel centre coordinates
    xs = x0 + (np.arange(cols) + 0.5) * PIXEL
    ys = y0 - (np.arange(rows) + 0.5) * PIXEL
    X, Y = np.meshgrid(xs, ys)

    # soil: brown with texture and uneven light
    light = 1 + 0.15 * np.sin(X / 3) * np.cos(Y / 4)
    soil = np.stack([140, 105, 75])[:, None, None] * light + rng.normal(0, 12, (3, rows, cols))
    plant = np.zeros((rows, cols), bool)

    plots = plot_grid(x0 + GAP, y0 - GAP, N_ROWS, N_COLS, PLOT_W, PLOT_H, GAP, CRS)
    plots["plant_radius_m"] = rng.uniform(0.06, 0.40, len(plots)).round(3)  # earlier to later growth
    for geom, radius in zip(plots.geometry, plots["plant_radius_m"]):
        left, bottom, right, top = geom.bounds
        for rx in np.arange(left + ROW_SPACING / 2, right, ROW_SPACING):
            for py in np.arange(bottom + PLANT_SPACING / 2, top, PLANT_SPACING):
                r = radius * rng.uniform(0.7, 1.3)
                cx, cy = rx + rng.normal(0, 0.03), py + rng.normal(0, 0.03)
                c0, c1 = int((cx - r - x0) / PIXEL), int((cx + r - x0) / PIXEL) + 1
                r0, r1 = int((y0 - cy - r) / PIXEL), int((y0 - cy + r) / PIXEL) + 1
                c0, r0 = max(c0, 0), max(r0, 0)
                sub = (X[r0:r1, c0:c1] - cx) ** 2 + (Y[r0:r1, c0:c1] - cy) ** 2 < r ** 2
                # keep canopy inside the plot
                sub &= (X[r0:r1, c0:c1] > left) & (X[r0:r1, c0:c1] < right)
                sub &= (Y[r0:r1, c0:c1] > bottom) & (Y[r0:r1, c0:c1] < top)
                plant[r0:r1, c0:c1] |= sub

    leaf = np.stack([70, 125, 55])[:, None, None] * light + rng.normal(0, 14, (3, rows, cols))
    img = np.where(plant, leaf, soil).clip(0, 255).astype("uint8")

    # true cover from the generating mask
    from canopy_cover import cover_per_plot
    profile = {"transform": transform, "crs": CRS}
    plots["true_cover"] = cover_per_plot(plant, profile, plots)["canopy_cover"].round(4)
    plots["source"] = "synthetic"

    out = Path(out_dir)
    out.mkdir(exist_ok=True)
    with rasterio.open(out / "synthetic_trial.tif", "w", driver="GTiff", width=cols, height=rows,
                       count=3, dtype="uint8", crs=CRS, transform=transform,
                       compress="deflate", photometric="RGB") as dst:
        dst.write(img)
        dst.update_tags(SOURCE="SYNTHETIC image made by make_demo_image.py, not a real field")
    plots.to_file(out / "synthetic_plots.geojson", driver="GeoJSON")
    return out


if __name__ == "__main__":
    print("written to", make())
