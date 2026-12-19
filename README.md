# Crop canopy cover from drone images

**Start here:** (canopy_cover.ipynb) walks through the method step by step.


Canopy cover, the share of ground covered by green leaves seen from above, is a quick measure of crop establishment and growth. This project measures it in every plot of a field trial from an RGB drone orthomosaic.

[Estimated against true canopy cover for 24 plots](canopy_cover_check.png)

**Result:** on a synthetic trial of 24 plots, cover is estimated to within 1.5 percentage points on average (largest error 3.3 points), and moving the threshold by ±0.05 changes the mean error by less than one point.

**The test image is synthetic**, made by `make_demo_image.py` with a known cover in each plot, so the method can be checked against a true answer. Real images add shadows, weeds and changing light, so errors there will be larger.

## Method

1. Read the georeferenced orthomosaic (GeoTIFF) with `rasterio`.
2. Compute the Excess Green index, ExG = 2g − r − b, on chromatic coordinates (each band divided by R + G + B).
3. Split plant from soil with Otsu's threshold on ExG.
4. For each plot polygon (`geopandas`), cover = share of pixels that are plant. Plots can be shrunk first to leave out edges and guard rows.

## Run it

```
pip install -r requirements.txt
python make_demo_image.py
jupyter notebook canopy_cover.ipynb
python -m pytest
```

On your own data:

```python
import geopandas as gpd
from canopy_cover import read_rgb, canopy_mask, cover_per_plot

rgb, profile = read_rgb("orthomosaic.tif")
mask, threshold = canopy_mask(rgb)
plots = gpd.read_file("plots.geojson")  # or a shapefile; reprojected to the image's CRS
cover = cover_per_plot(mask, profile, plots, buffer=-0.2)
```

## Next steps

- Check the method against measured ground cover in a public drone dataset, such as [TTADDA-UAV](https://pmc.ncbi.nlm.nih.gov/articles/PMC12433462/), which publishes RGB orthomosaics with ground-coverage measurements.
- Run it on every flight of a season and fit a growth curve to cover over time in each plot, to date crop emergence with an error estimate.

## Files

- `canopy_cover.py`: the method
- `make_demo_image.py`: makes the synthetic test image and plot boundaries
- `canopy_cover.ipynb`: the analysis, with results
- `test_canopy_cover.py`: checks, run on every push by GitHub Actions
