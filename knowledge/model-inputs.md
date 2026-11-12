# Axelrod model inputs and outputs

## What this application predicts

Axelrod accepts eight numeric drilling inputs and returns three model estimates: `ROP_Average`, `ROP_Cut_Unit`, and `ROP_Fast`. The predictions are estimates from the trained model, not operating targets, measured values, or safety limits. The repository does not document the output units or the model's training range; use the model's original data dictionary for those details.

## Input fields

- `ad_rop_sp`: the application labels this field "AD ROP SP". The exact expansion of AD, source system, and unit are not documented in this repository.
- `ad_torque_sp`: the application labels this field "Torque SP". It is an input feature; its unit and exact control-system meaning are not documented here.
- `accum_trip_in`: an input feature named "Accum Trip In". The repository does not define its unit or whether it is a count, state, or cumulative measurement.
- `datetime`: a Unix timestamp expressed in milliseconds. The API validates it as a non-negative timestamp.
- `depth_of_cut`: the dashboard label for this input. Its precise drilling definition and unit are not specified in the repository.
- `hook_load`: a drilling signal commonly associated with load measured at the hook. The app does not declare a unit; units depend on the source system and training data.
- `total_gas`: a drilling signal labeled "Total Gas". Its measurement basis and unit are not documented here.
- `wc_bit_weight`: a model input preserved under its dataset name. The repository does not define the abbreviation WC or its unit, so do not assume it is interchangeable with standardized weight on bit (WOB).

## Interpreting predictions

Keep input definitions, units, and acceptable ranges consistent with the model's training dataset. A plausible-looking value does not guarantee a valid or safe operating condition. ROP alone is not a measure of well integrity or operational safety; decisions must follow the approved well program and be made by qualified personnel using current well data.
