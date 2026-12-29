# ERIWATCH AI — Data Quality Report

## Database Reconciliation (`backend/eriwatch.db`)

- **Total `water_bodies`:** `74,259` (`74,251` official NWIC + `8` demonstration)
- **Total `water_body_boundaries`:** `74,259` (`100.0%` geometry completeness)
- **SQLite RTree (`wb_rtree` / `wb_rtree_map`):** `74,259` / `74,259`
- **Duplicate `(source_dataset, source_feature_id)` rows:** `0`
- **Orphan boundaries:** `0`
- **Orphan RTree entries:** `0`

## Geometry Repair Log

| State | Source Features | Valid | Repaired (`buffer(0)`) | Invalid | Reproj Failures | Unnamed Count |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tamil Nadu | `64,493` | `64,493` | `57` | `0` | `0` | `64,480` |
| Kerala | `9,196` | `9,196` | `2` | `0` | `0` | `9,032` |
| Puducherry | `562` | `562` | `0` | `0` | `0` | `562` |

## Known Quality Constraints
- District column is absent in all three official NWIC archives; stored strictly as `"Unknown"`.
- Unnamed features preserve blank `wetname` in `source_properties` and use neutral display labels (`Unnamed {level_iii} (NWIC #{id})`).
- Raw NWIC attributes (`area_ha`, `wetcode`, `aqveg`, `turbidity`, `level_i`–`l4type`, `src_agency`, `ds_name`, `shape_length`, `shape_area`) are retained verbatim in `source_properties`.
