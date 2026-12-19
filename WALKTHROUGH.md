# How the canopy cover code works: a walkthrough

Read this beside `canopy_cover.py`. The whole method fits in about 90 lines and five functions.

## The idea in one paragraph

A drone photo is a grid of pixels, and each pixel has three numbers: red, green and blue. Leaves are greener than soil. So we give every pixel a "greenness" score, choose a cut-off score that separates plant from soil, and then, inside each plot, count what share of the pixels are plant. That share is the canopy cover, from 0 (bare soil) to 1 (fully covered).

## Step 1: read the image (`read_rgb`, line 17)

```python
with rasterio.open(path) as src:
    rgb = src.read([1, 2, 3]).astype(float)
    profile = src.profile
```

- `rasterio` opens a **GeoTIFF**: an image that also knows where it is on Earth.
- `rgb` is a 3D array with shape `(3, rows, cols)`: layer 0 is red, 1 is green, 2 is blue.
- `profile` holds the map information. The key part is `profile["transform"]`, which converts a pixel's row and column into map coordinates (metres east and north). Without it we couldn't match pixels to plots.
- Pixels marked "no data" (outside the flown area) are set to `NaN` so they are ignored later.

## Step 2: score greenness (`excess_green`, line 27)

```python
total = rgb.sum(axis=0)
r, g, b = rgb / total
exg = 2 * g - r - b
```

- First each band is divided by R + G + B. This gives **chromatic coordinates**: the *proportion* of red, green and blue in the pixel. A leaf in sun and the same leaf in shade then have similar values, because brightness cancels out.
- **Excess Green (ExG) = 2g − r − b.** It is high when green dominates (leaves, about 0.3) and near zero or negative for soil.
- Black pixels (R + G + B = 0) would divide by zero, so they become `NaN`.

Try it: a leaf pixel (70, 125, 55) gives about 0.30; a soil pixel (140, 105, 75) gives about −0.03.

## Step 3: choose the cut-off (`otsu_threshold`, line 37)

We need one number: above it is plant, below it is soil. Picking it by hand would change between images, so we use **Otsu's method**, which picks it from the image itself.

1. Make a histogram of all ExG values (256 bins). On a field image it usually has two humps: soil and leaves.
2. Try every bin as the cut-off. For each, split the pixels into two groups and measure how far apart the two group means are, weighted by group sizes (`between = w0 * w1 * (m0 - m1) ** 2`). This is the "between-class variance".
3. Keep the cut-off where that value is largest: the split that best separates the two humps.

The `cumsum` lines just compute group sizes (`w0`, `w1`) and means (`m0`, `m1`) for all cut-offs at once, instead of looping.

## Step 4: make the plant mask (`canopy_mask`, line 52)

```python
return exg > threshold, threshold
```

The result is a **mask**: an array of True (plant) and False (soil), the same size as the image. This is the green and white picture in the notebook.

## Step 5: cover per plot (`cover_per_plot`, line 71)

The plots are polygons in a `geopandas` GeoDataFrame (read from a GeoJSON or shapefile).

```python
inside = geometry_mask([geom], out_shape=mask.shape, transform=profile["transform"], invert=True)
covers.append(float(mask[inside].mean()))
```

- If the plots and the image use different coordinate systems, the plots are reprojected first (`to_crs`).
- `geometry_mask` "draws" one polygon onto a pixel grid, using the image's transform, and returns True for pixels inside the plot.
- `mask[inside]` picks the plant/soil values of just those pixels. The mean of True/False values is the share that are True: that's the canopy cover.
- `buffer=-0.10` shrinks each plot by 10 cm first, so edge pixels (and on a real trial, guard rows) are left out.

`plot_grid` (line 60) is a helper that builds a neat grid of rectangular plots, used for the synthetic trial.

## How we know it works

`make_demo_image.py` draws a **synthetic** trial: 24 plots of crop rows with plants of random size, on noisy brown soil, with uneven light. Because we draw the plants ourselves, we know the true cover of each plot. The notebook then runs steps 1 to 5 and compares:

- mean error 1.5 percentage points, largest 3.3;
- moving the threshold by ±0.05 changes the mean error by under 1 point.

`test_canopy_cover.py` checks each function on tiny examples where the answer is obvious (for example, an image whose left half is plant, split into a left and a right plot, must give cover 1.0 and 0.0). Run them with `python -m pytest`.

## Words to know for an interview

- **Orthomosaic**: many drone photos stitched and corrected into one map-accurate image.
- **GeoTIFF, CRS, affine transform**: image file with location; the coordinate system; the pixel-to-map formula.
- **Vegetation index**: a formula on bands that highlights plants (ExG for RGB; NDVI when there is a near-infrared band).
- **Otsu's threshold**: automatic cut-off that best splits a two-humped histogram.
- **Zonal statistics**: summarising raster pixels inside polygons, which is what step 5 does.

## Known limits (good to say out loud)

Shadows, weeds, stones, dead or yellow leaves and very low sun all blur the split between plant and soil. Weeds between rows would count as crop. The next step is to test on a real public dataset with measured ground cover, and to track cover over a season to date emergence.
