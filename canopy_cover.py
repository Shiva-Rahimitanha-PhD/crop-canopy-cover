"""Canopy cover per plot from an RGB drone orthomosaic.

Steps
1. Read the orthomosaic (a GeoTIFF) with rasterio.
2. Compute the Excess Green index, ExG = 2g - r - b, on chromatic
   coordinates (each band divided by R + G + B), so brightness matters less.
3. Split plant from soil with Otsu's threshold on ExG.
4. For each plot polygon, canopy cover = share of its pixels that are plant.
"""
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from shapely.geometry import box


def read_rgb(path):
    """Return the first three bands as a float array (3, rows, cols) and the raster profile."""
    with rasterio.open(path) as src:
        rgb = src.read([1, 2, 3]).astype(float)
        profile = src.profile
        if src.nodata is not None:
            rgb[:, src.read(1) == src.nodata] = np.nan
    return rgb, profile


def excess_green(rgb):
    """Excess Green index on chromatic coordinates. NaN where R + G + B is zero."""
    total = rgb.sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r, g, b = rgb / total
    exg = 2 * g - r - b
    exg[~np.isfinite(exg)] = np.nan
    return exg


def otsu_threshold(values, bins=256):
    """Otsu's threshold: the value that best separates two classes of pixels."""
    v = values[np.isfinite(values)]
    counts, edges = np.histogram(v, bins=bins)
    centres = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(counts)
    w1 = w0[-1] - w0
    m0 = np.cumsum(counts * centres) / np.maximum(w0, 1)
    m1 = (np.sum(counts * centres) - np.cumsum(counts * centres)) / np.maximum(w1, 1)
    between = w0 * w1 * (m0 - m1) ** 2
    # with a clear gap between the classes many thresholds tie: take the middle one
    best = np.flatnonzero(between >= between.max() * (1 - 1e-9))
    return float(centres[best].mean())


def canopy_mask(rgb, threshold=None):
    """Boolean plant mask and the ExG threshold used (Otsu's if none is given)."""
    exg = excess_green(rgb)
    if threshold is None:
        threshold = otsu_threshold(exg)
    return exg > threshold, threshold


def plot_grid(x0, y0, n_rows, n_cols, width, height, gap, crs):
    """Rectangular trial plots, numbered row by row from the top-left corner (map units)."""
    plots = []
    for i in range(n_rows):
        for j in range(n_cols):
            left = x0 + j * (width + gap)
            top = y0 - i * (height + gap)
            plots.append({"plot": i * n_cols + j + 1, "geometry": box(left, top - height, left + width, top)})
    return gpd.GeoDataFrame(plots, crs=crs)


def cover_per_plot(mask, profile, plots, buffer=0.0):
    """Canopy cover (0-1) for each plot polygon.

    buffer < 0 shrinks each plot first, to leave out edge rows and paths.
    """
    if plots.crs is not None and profile["crs"] is not None and plots.crs != profile["crs"]:
        plots = plots.to_crs(profile["crs"])
    out = plots.copy()
    covers, n_pixels = [], []
    for geom in plots.geometry:
        if buffer:
            geom = geom.buffer(buffer)
        inside = geometry_mask([geom], out_shape=mask.shape, transform=profile["transform"], invert=True)
        n = int(inside.sum())
        n_pixels.append(n)
        covers.append(float(mask[inside].mean()) if n else np.nan)
    out["canopy_cover"] = covers
    out["n_pixels"] = n_pixels
    return out
