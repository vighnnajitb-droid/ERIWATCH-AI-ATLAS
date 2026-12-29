# ERIWATCH AI — ML Methodology & Limitations

## 1. Water Detection (`water_detection.py`)
- **NDWI** = `(B03 - B08) / (B03 + B08)` (McFeeters, 1996)
- **MNDWI** = `(B03 - B11) / (B03 + B11)` (Xu, 2006) — better suppresses built-up land noise around urban lakes.
- **Classification:** Otsu adaptive thresholding over cloud/shadow-masked valid pixels (SCL classes 0, 1, 3, 8, 9, 10 excluded), or user-specified threshold override.
- **Limitation:** Optical water-spread estimates horizontal surface area only — **not** depth, water level, or stored volume.

## 2. Anomaly Detection (`anomaly_detector.py`)
- **Algorithm:** Scikit-learn `IsolationForest` (`n_estimators=120`, `random_state=42`) combined with monthly seasonal Z-score thresholds.
- **Features:** Same-month seasonal deviation %, seasonal Z-score, month-on-month shift %, and rainfall anomaly %.
- **Attribution:** Normalized standardized absolute contributions indicate statistical association only — **not** causal proof.

## 3. Water-Spread Forecasting (`water_forecaster.py`)
- **Primary Model:** `RandomForestRegressor` (auto-switches to `XGBRegressor` when `xgboost` is installed) trained on lagged water-spread area (`t-1`, `t-2`), rainfall (`t`, `t-1`), and cyclical month encoding (`sin`/`cos`).
- **Fallback:** `SeasonalStatisticalBaseline` when fewer than 12 monthly observations exist.
- **Evaluation:** Real time-series holdout (MAE and RMSE in km²) computed on the most recent 4 observations.
- **Uncertainty:** Residual-scaled prediction intervals expanding across the 1–6 month forecast horizon. Always labeled **experimental**.

## 4. Encroachment Screening & Water-Quality Proxies
- **Encroachment Screening:** Compares 90th-percentile peak mapped water extent between earlier and recent monitoring halves. **Never** establishes legal encroachment.
- **Water-Quality Proxies:** NDTI (`(B04-B03)/(B04+B03)`), NDVI (`(B08-B04)/(B08+B04)`), and NDCI-like green/red ratios. **Never** replaces laboratory testing or certifies drinking-water safety.

## 5. Water-Body Health Index (`health_index.py`)
- Transparent 0–100 weighted average of 6 sub-indicators: water-spread level, seasonal stability, rainfall-adjusted variation, indicator availability, observation reliability, and verified community signal. Weights are interactively adjustable in the UI.
