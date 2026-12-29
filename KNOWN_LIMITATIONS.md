# ERIWATCH AI — Known Limitations

1. **District Attribution:** The official NWIC GeoJSON archives do not contain a `district` column; all `74,251` imported records intentionally store `"Unknown"` until spatially joined with official Survey of India / NWIC District Boundary polygons.
2. **Unnamed Water Bodies:** Most smaller tanks/ponds (`TN: 64,480`, `KL: 9,032`, `PY: 562`) have empty `wetname` fields in the source archive.
3. **River Networks & Live Flow:** Current `6` river/channel segments remain conceptual alignments labeled `demonstration_schematic`. Live river discharge/flow rates and water-level gauge readings are explicitly marked `"Data unavailable"`.
4. **Live Satellite Imagery:** `cdse_client.py` implements OAuth2 token acquisition, catalogue search, and bounded downloads, but live execution requires configuring `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` in `.env`. Current raster processing runs on explicitly labeled synthetic Sentinel-2-structured `.npz` test scenes.
5. **Optical Water-Spread Scope:** NDWI/MNDWI estimates horizontal surface water-spread area only — never water depth, stored volume, drinking-water safety, or legal encroachment.
6. **Historical Time Series:** Only the 8 demonstration Digital Twins carry 24-month historical series; official NWIC inventory records store verified geometry and metadata without fabricated historical observations.
7. **Browser Testing:** Automated headless browser click-through QA has not yet been executed inside this CLI environment; verify map tile loading and UI interactions locally with internet access.
