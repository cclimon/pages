# Embassies of Madrid

Flag map of embassies in Madrid, styled after the "Embassies of London" poster.

    pip install matplotlib shapely scipy numpy cairosvg pillow
    python make_map.py [out.png]

- `embassies.csv` - iso code, country, lat, lon, precision (`street` / `area`).
  Positions are hand-compiled approximations, **not geocoded**. Replace lat/lon
  (e.g. from Nominatim/Wikipedia addresses) to sharpen the map; add rows freely
  (a matching `flags/<iso>.svg` is needed).
- `flags/` - SVGs from the `flag-icons` package (MIT).
- Basemap (river, parks, avenues, district areas) is schematic, hand-drawn in
  `make_map.py`. For a real basemap, swap in OSM / Ayuntamiento de Madrid
  open-data layers.
