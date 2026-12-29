# ERIWATCH AI — Dataset Documentation

## Study Area: Tamil Nadu, India (8 Real Water Bodies)

| ID | Name | District | Basin | Category | Ref Area (km²) | Coordinates |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| `WB-TN-001` | Chembarambakkam Lake | Kanchipuram | Adyar Basin | reservoir | 25.50 | 13.0124°N, 80.0596°E |
| `WB-TN-002` | Puzhal (Red Hills) Lake | Tiruvallur | Kosasthalaiyar Basin | reservoir | 18.20 | 13.1650°N, 80.1750°E |
| `WB-TN-003` | Poondi Reservoir | Tiruvallur | Kosasthalaiyar Basin | reservoir | 32.60 | 13.1869°N, 79.8655°E |
| `WB-TN-004` | Cholavaram Lake | Tiruvallur | Kosasthalaiyar Basin | reservoir | 6.60 | 13.2186°N, 80.1460°E |
| `WB-TN-005` | Veeranam Lake | Cuddalore | Lower Cauvery Basin | tank | 26.00 | 11.3519°N, 79.5469°E |
| `WB-TN-006` | Madurantakam Lake | Chengalpattu | Palar Basin | tank | 9.80 | 12.5015°N, 79.8780°E |
| `WB-TN-007` | Velachery Lake | Chennai | Adyar-Pallikaranai Basin | lake | 0.55 | 12.9840°N, 80.2209°E |
| `WB-TN-008` | Pallikaranai Marsh Wetland | Chennai | Adyar-Pallikaranai Basin | wetland | 6.90 | 12.9367°N, 80.2141°E |

## Provenance & Replacing With Live Feeds

- **Seeded mode:** `demonstration` — 24 monthly records (Jan 2025 – Dec 2026) shaped around coastal Tamil Nadu's Northeast Monsoon (Oct–Dec peak, May–Jun trough), with deliberate stress anomalies injected on Madurantakam Lake, Velachery Lake, and Pallikaranai Marsh Wetland for repeatable hackathon demonstration.
- **Test Rasters:** 16 synthetic Sentinel-2-structured multi-band `.npz` files (`B02`, `B03`, `B04`, `B08`, `B11`, `SCL`) generated in `backend/app/data/scenes/` so live NDWI/MNDWI band math and cloud masking execute locally.
- **Live Integration Path:** Populate `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` in `.env` and swap in real Copernicus Data Space Ecosystem Sentinel-2 L2A GeoTIFFs (read directly by `process_satellite_scene()` when `rasterio` is installed), plus IMD/India-WRIS rainfall feeds.
