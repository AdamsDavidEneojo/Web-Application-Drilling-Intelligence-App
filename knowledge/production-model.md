# Volve production estimator

## What the estimator predicts

Axelrod's production estimator predicts three daily production targets from the Equinor Volve production workbook: `BORE_OIL_VOL` (oil), `BORE_GAS_VOL` (gas), and `BORE_WAT_VOL` (water). It uses a multi-output random forest. The estimator is available at `/production` and its API routes are `GET /api/production/status` and `POST /api/production/predict`.

## Production model inputs

The model features are production date (`DATEPRD`), well code (`NPD_WELL_BORE_CODE`), on-stream hours (`ON_STREAM_HRS`), average downhole pressure (`AVG_DOWNHOLE_PRESSURE`), average downhole temperature (`AVG_DOWNHOLE_TEMPERATURE`), average tubing pressure drop (`AVG_DP_TUBING`), average annulus pressure (`AVG_ANNULUS_PRESS`), average choke size (`AVG_CHOKE_SIZE_P`), average wellhead pressure (`AVG_WHP_P`), average wellhead temperature (`AVG_WHT_P`), and choke pressure drop (`DP_CHOKE_SIZE`). Blank measurements are imputed using medians learned from the training records. Well code and date are required. The source notebook does not document measurement or production units; output values remain in the workbook's original units.

## Training and limits

The build-time training script excludes any record without all three observed production targets, then uses the chronologically latest 20 percent of observed records as a holdout for the displayed R-squared metrics. The final estimator is refit on all records with observed targets. The source notebook's original reported random-split scores are not reused because it filled missing target values before model evaluation. The app accepts dates only within the dataset's date range. This is a historical-data estimate, not a forward forecast, and holdout scores do not establish future field performance. Do not use it for operational, commercial, or safety decisions.

## Data source

The workbook is the Equinor Volve field production dataset, provided by Equinor for research, study, and development. See the official [Volve data-sharing page](https://www.equinor.com/energy/volve-data-sharing) and the attribution note in `data/README.md`.
