CONUS daily maximum temperature: four-panel figure
=================================================
Selected date: July 15, 2012.

Outputs
  conus_tmax_2012-07-15.png — 400 dpi, 6800 × 4320 pixels
  conus_tmax_2012-07-15.pdf — publication export with raster temperature layers
  preview.png — smaller preview
  stations_plotted_2012-07-15.csv — exact station IDs, coordinates, values and flags
  validation.json — data, coordinate, date and radius checks
  provenance.json — retrieval URLs and checksums of cached source files
  compression_validation.json — byte-for-byte variable checks for the losslessly
     compressed Daymet source cache

Panels
  a. Daymet V4 daily Tmax, 1 km native Lambert conformal conic grid. Retrieved
     from the NCAR/UCAR mirror, dataset d682806. Geographic subsetting retains
     every original cell in the requested native-grid rectangle.
  b. gridMET daily Tmax, 1/24 degree native latitude/longitude grid (~4 km).
     Kelvin values are converted to degrees Celsius after CF scale/offset decoding.
  c. NARR 2 m air temperature, ~32 km native Lambert conformal conic grid.
     IMPORTANT: this panel is the maximum of eight instantaneous temperatures
     at 00, 03, 06, 09, 12, 15, 18 and 21 UTC on July 15. It is a sampled daily
     maximum, not a continuous daily Tmax measurement. Peaks between readings
     can be missed. The archive's daily mean is not substituted for Tmax.
  d. NOAA GHCN-Daily stations assigned to the 48 contiguous states or DC with a
     nonmissing TMAX observation and blank quality flag on July 15, 2012.
     This is the complete available daily Tmax subset, not every historical
     station or every NOAA sensor network. Units are decoded from tenths of °C.
     Measurement and source flags are retained in the exported station CSV.
     State membership retains coastal and border stations that may lie just
     outside a generalized cartographic land outline.

All panels share the Daymet projection, map extent and 10–45 °C color scale
(extended at either end). GridMET and NARR native cell corners are projected
to the map plane. Daymet is drawn in its own native projection with image
interpolation disabled. There is no spatial smoothing, averaging, decimation
or interpolation to a common analysis grid. At CONUS scale, many 1 km cells
are smaller than a display pixel. The PDF embeds the full native Daymet raster;
the finite-resolution PNG necessarily has a limited number of output pixels.

Each panel includes the same 110 × 110 km Chicago inset, centered at
41.8781 N, 87.6298 W. The geographic window is defined in the shared Daymet
projection. Native grid-cell edges are explicitly drawn in the three gridded
insets; a 20 km geodesic scale is provided in every inset. The station inset
uses lightly filled circles with clearly outlined 10 km geodesic radii.
Chicago is marked with a plus sign. A small source-window rectangle and a
dashed connector locate each inset on its CONUS map. Uppercase A–D are placed
separately from the panel titles. The figure has one informative main title
and no subtitles or caption text.

Station circles use a 10,000 m WGS84 geodesic radius, approximated by vertices
every 5 degrees of azimuth. They illustrate proximity and do not imply measured
representativeness or complete spatial coverage. Station points and circles
are colored by Tmax. Lakes are overlaid in white and state boundaries are drawn
above each layer. Gray land indicates missing gridded observations. Source
daily reporting windows differ: NARR uses the stated UTC window; gridMET days
end approximately at 07 UTC the following day; GHCN observing times vary.
This is a spatial illustration, not a validation of equality among products.

Reproduction
  To regenerate the figure from the included public data, no downloads are needed.
  From this folder:

  python3 -m venv /tmp/conus-weather-venv
  /tmp/conus-weather-venv/bin/pip install -r requirements.txt
  /tmp/conus-weather-venv/bin/python make_figure.py

  To retrieve missing source data instead:
  /tmp/conus-weather-venv/bin/python fetch_data.py

Run these commands from this folder. Network access is needed for dependency
installation and for source retrieval only when the supplied caches are absent.
NetCDF caches use lossless DEFLATE compression; no numeric quantization is used.
Every stored Daymet variable, including temperature, coordinates and projection,
was verified byte-for-byte against the original uncompressed cache.
The fetch script caches the annual GHCN CSV archive in /tmp and saves only the
selected day's US station records alongside the figure. It also retains the
downloaded GHCN metadata. Natural Earth 50m boundaries are cached in source_data.
The older ORNL THREDDS service now redirects to Earthdata login; the public
UCAR mirror is used for Daymet instead.

Sources and documentation
  Daymet: https://daac.ornl.gov/DAYMET/guides/Daymet_Daily_V4.html
  Daymet UCAR mirror: https://gdex.ucar.edu/datasets/d682806/
  gridMET: https://www.climatologylab.org/gridmet.html
  NARR: https://psl.noaa.gov/data/gridded/data.narr.html
  NOAA GHCN: https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt
  Natural Earth: https://www.naturalearthdata.com/
