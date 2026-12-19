import numpy as np
import pytest
from rasterio.transform import from_origin

from canopy_cover import canopy_mask, cover_per_plot, excess_green, otsu_threshold, plot_grid


def test_excess_green_is_high_for_leaves_and_low_for_soil():
    leaf = np.array([70, 125, 55], float)[:, None, None]
    soil = np.array([140, 105, 75], float)[:, None, None]
    assert excess_green(leaf)[0, 0] > 0.2
    assert excess_green(soil)[0, 0] < 0.05


def test_excess_green_ignores_black_pixels():
    assert np.isnan(excess_green(np.zeros((3, 1, 1)))[0, 0])


def test_otsu_splits_two_groups():
    rng = np.random.default_rng(0)
    values = np.concatenate([rng.normal(0, 0.02, 1000), rng.normal(0.4, 0.02, 1000)])
    assert 0.1 < otsu_threshold(values) < 0.3


def test_cover_per_plot_on_a_known_mask():
    # 10 x 10 pixels of 1 m; left half plant, right half soil
    mask = np.zeros((10, 10), bool)
    mask[:, :5] = True
    profile = {"transform": from_origin(0, 10, 1, 1), "crs": "EPSG:32630"}
    plots = plot_grid(0, 10, 1, 2, width=5, height=10, gap=0, crs="EPSG:32630")
    cover = cover_per_plot(mask, profile, plots)["canopy_cover"].tolist()
    assert cover == pytest.approx([1.0, 0.0])


def test_canopy_mask_on_a_two_colour_image():
    img = np.empty((3, 20, 20))
    img[:, :, :10] = np.array([70, 125, 55])[:, None, None]   # leaves
    img[:, :, 10:] = np.array([140, 105, 75])[:, None, None]  # soil
    mask, _ = canopy_mask(img)
    assert mask[:, :10].all() and not mask[:, 10:].any()


def test_synthetic_image_cover_is_close_to_truth(tmp_path):
    import geopandas as gpd
    from canopy_cover import read_rgb
    from make_demo_image import make

    out = make(tmp_path)
    rgb, profile = read_rgb(out / "synthetic_trial.tif")
    mask, _ = canopy_mask(rgb)
    plots = gpd.read_file(out / "synthetic_plots.geojson")
    est = cover_per_plot(mask, profile, plots)
    assert np.abs(est["canopy_cover"] - est["true_cover"]).mean() < 0.05
