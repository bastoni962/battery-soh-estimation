# Battery state of health from one ordinary discharge

**Bachelor thesis · B.Sc. Electrical Engineering · German Jordanian University · Oct 2025 – Jan 2026**

A Python pipeline and four machine-learning models that estimate the **state of health (SOH)** of a
lithium-ion cell from the signals a device logs anyway (voltage, current, temperature), without a
dedicated capacity test. Built on the public NASA PCoE battery data set.

| | |
|---|---|
| Raw data rows extracted | **2,131,626** |
| Clean discharge cycles | **636**, zero missing values |
| Models compared | Extra Trees · XGBoost · MLP (Keras) · LSTM |
| Best result on a cell the model never saw | **R² 0.99, RMSE 0.9 SOH points** (Extra Trees, B0018) |

Full write-up with every step: **[laithbastoni.com/projects/battery-health](https://www.laithbastoni.com/projects/battery-health/)**

---

## Contents

1. [The problem](#the-problem)
2. [Data](#data)
3. [Pipeline](#pipeline)
4. [Features](#features)
5. [Models](#models)
6. [How the models are tested](#how-the-models-are-tested)
7. [Results](#results)
8. [Where it failed](#where-it-failed)
9. [Repository structure](#repository-structure)
10. [Setup](#setup)
11. [How AI tools were used](#how-ai-tools-were-used)
12. [Next steps](#next-steps)

## The problem

State of health is today's capacity divided by the capacity on the cell's first cycle:

```
SOH = Q_cycle / Q_first        (Q = discharged capacity in Ah)
```

A new cell is at 100 %. End of life is usually somewhere between 70 % and 80 %. Measuring Q needs a full,
controlled discharge, which battery storage systems, e-bikes or field sensors almost never get. They do log
voltage, current and temperature all the time. **Can a model learn the link between those everyday signals
and the true SOH, and then estimate SOH for a cell it has never seen?**

This is supervised regression. It needs three things, in this order: clean data, informative features and an
honest test.

## Data

[NASA PCoE Li-ion Battery Data Set](https://www.nasa.gov/ames/intelligent-systems/pcoe/datasets/)
(Saha & Goebel, 2007). Four 18650 cells were charged, discharged and impedance-tested again and again at room
temperature until they wore out.

| Cell  | Test records | Discharge cycles | Lowest SOH |
|-------|-------------:|-----------------:|-----------:|
| B0005 | 616 | 168 | ≈ 69 % |
| B0006 | 616 | 168 | ≈ 57 % |
| B0007 | 616 | 168 | ≈ 74 % |
| B0018 | 319 | 132 | ≈ 72 % |

The raw files are nested MATLAB `.mat` structures: each cell holds a list of tests, each test holds arrays
of time, voltage, current and temperature, and impedance tests hold complex arrays of different lengths.
The data set is **not** included here; see [`data/README.md`](data/README.md).

<p align="center"><img src="results/figures/03_soh_fade_all_cells.png" width="640" alt="SOH fade of the four cells"></p>

## Pipeline

```
 .mat files ──► per-cycle CSVs ──► normalized table per cell ──► NaN reports ──► discharge-only, clean
 (nested)       charge / discharge   one 12-column schema         ≥30 % missing      636 cycles × 33 features
                / impedance          (2.13 M rows)                 = bad cycle        0 missing values
                                                                         │
                         ┌───────────────────────────────────────────────┘
                         ▼
          SOH label per cycle  ──►  features  ──►  Extra Trees / XGBoost / MLP / LSTM
          (capacity / first capacity)               tested leave-one-battery-out
```

Cleaning, step by step (most of the work went here; nothing was trained until the data was provably clean):

1. **Extract**: split every `.mat` file into one CSV per cycle and type: 2,131,626 rows for the four cells.
2. **Fix the structure**: pad uneven impedance arrays to equal length, force every value to a number (failures become NaN), bring all cells into one 12-column layout.
3. **Find bad cycles**: a missing-value report per cycle; a cycle with 30 % or more missing values is flagged.
4. **Filter**: keep discharge cycles only (185,721 rows), drop cycles with fewer than 30 points, drop rows without time / voltage / current / temperature, remove infinities.
5. **Verify**: assert in code that the final data set has 0 missing values (636 cycles × 33 features), then plot SOH for every cell to confirm the curves are physically sensible.

| Discharge voltage, B0005 | Capacity and SOH, B0006 |
|---|---|
| ![](results/figures/01_discharge_curves_B0005.png) | ![](results/figures/04_capacity_soh_B0006.png) |

As a cell ages, the voltage reaches the cut-off earlier. The small upward jumps in capacity are recovery after
rest periods, a real effect and not a data error. **The ageing signal is in the shape and timing of the
voltage curve**, so that is where the features come from.

## Features

Each model family needs its input in a different form, so there are three representations:

| Representation | Used by | Content |
|---|---|---|
| Cycle features | Extra Trees, XGBoost | time to fall to 3.8 / 3.6 / 3.4 / 3.2 / 3.0 V; voltage and temperature at 10 / 50 / 90 % of the discharge; early voltage drop (proxy for internal resistance); slopes; energy; duration. 27–33 values per cycle |
| Resampled signals | MLP | each cycle resampled to 50 points of voltage, current, temperature plus dV/dt, dI/dt, dT/dt; scaled |
| SOH history | LSTM | window of the previous 10 SOH values, used to forecast the next one |

## Models

| Model | Idea | + | − |
|---|---|---|---|
| **Extra Trees** | bagging: hundreds of randomised decision trees, answer = average | fast, little tuning, strong on small tables | cannot predict outside the training range |
| **XGBoost** | boosting: trees added one after another, each fixing the last (lr 0.03, depth 4, early stopping) | often the most accurate on tables | more settings; same range limit |
| **MLP (Keras)** | dense network learning straight from the resampled signals | learns its own features | needs scaling and more data; harder to explain |
| **LSTM** | recurrent network forecasting the next SOH from the last 10 (my first model, Oct 2025) | follows trends well | needs past capacity values, which a field device does not have |

## How the models are tested

A random train/test split puts neighbouring cycles of the same cell into both sets. The score looks perfect
and means nothing. So a **whole cell is always held back**, the way a new unit from a new batch arrives
(**leave-one-battery-out**). The scaler is fitted on the training cells only.

Metrics: RMSE and MAE (error in SOH, 0.01 = 1 percentage point) and R² (share of variance explained).

## Results

**Unseen cells** (models trained on B0005 + B0007):

| Model | B0018 · R² | B0018 · RMSE | B0006 · R² | B0006 · RMSE |
|---|---:|---:|---:|---:|
| Extra Trees, 27 cycle features | **0.99** | **0.9 pts** | 0.80 | 5.5 pts |
| MLP (Keras), 50 points per cycle | 0.95 | 1.9 pts | 0.80 | 5.5 pts |

**XGBoost, leave-one-battery-out over all four cells:** mean R² 0.81, mean RMSE 4.1 pts
([per-cell metrics](results/metrics/xgboost_lobo_per_cell.csv)).

**LSTM** on a random split of SOH sequences: RMSE 1.3 pts, MAE 0.8 pts. It needs measured capacity history
and uses a random split, so it is not comparable with the models above.

| Extra Trees, unseen B0018 | MLP, unseen B0018 |
|---|---|
| ![](results/figures/05_extratrees_unseen_B0018.png) | ![](results/figures/08_mlp_unseen_B0018.png) |

**Re-run check (Dec 2026).** Every notebook in this repository was run again top to bottom with the four NASA
files and current library versions (see `requirements.txt`), with no errors. The outputs saved in the notebooks
are from that run.

| Notebook | Original result | Re-run |
|---|---|---|
| 04 Extra Trees, unseen B0018 / B0006 | R² 0.99 / 0.80 | R² 0.990 / 0.802 (identical) |
| 03 MLP, unseen B0018 / B0006 | R² 0.95 / 0.80 | R² 0.946 / 0.817 |
| 05 XGBoost LOBO, mean of 4 cells | R² 0.81, RMSE 4.1 pts | R² 0.82, RMSE 4.0 pts |
| 01 LSTM, random split | MAE 0.80 pts | MAE 0.85 pts |

Small differences come from neural-network randomness and newer XGBoost / TensorFlow versions.

**What the models listen to.** Permutation importance of the MLP ranks cell voltage first (an aged cell sags
faster under the same load) and the temperature rate dT/dt second (higher internal resistance turns more energy
into heat). For Extra Trees the top features are the time to fall to 3.6 V and 3.4 V: the same story from
another angle.

| MLP permutation importance | Extra Trees feature importance |
|---|---|
| ![](results/figures/10_mlp_permutation_importance.png) | ![](results/figures/07_extratrees_feature_importance.png) |

## Where it failed

<p align="center"><img src="results/figures/06_extratrees_unseen_B0006_floor.png" width="420" alt="B0006 prediction flattens at about 70 %"></p>

On unseen cell **B0006** the prediction flattens at about 69.5 % while the cell keeps falling to about 57 %.

* **Root cause:** tree models cannot predict outside the range they were trained on. The lowest SOH in the training cells was 69.3 %, almost exactly where the prediction stops.
* **What I tried:** an outlier score (PCA distance, fitted on the training cells only) that switches on a Ridge correction only for unusual cells. In the XGBoost run it raised B0006 from R² 0.61 to 0.66: better, not solved.
* **Lesson:** an R² of 0.80 sounds acceptable; only the plot shows the hard floor. I look at every prediction before I believe a number.

Other results I did not trust at first: R² = 1.00 on B0005/B0007 in a test script (those were training cells,
so it means nothing, and is not reported), and a loss curve that looked fine while the per-cycle R² on the
validation cell was negative (fixed by judging on cycle-level RMSE and R², not loss).

## Repository structure

```
battery-soh-estimation/
├── notebooks/
│   ├── 01_lstm_soh_forecast.ipynb              # first model (Oct 2025): LSTM on SOH history
│   ├── 02_data_extraction_cleaning_eda.ipynb   # .mat → CSV, NaN reports, merge, plots, statistics
│   ├── 03_mlp_keras.ipynb                      # MLP on 50-point resampled cycles + test on unseen cells
│   ├── 04_extra_trees.ipynb                    # cycle features + Extra Trees + test on unseen cells
│   └── 05_full_pipeline_xgboost_lobo.ipynb     # final end-to-end pipeline, XGBoost, LOBO, B0006 correction
├── results/
│   ├── figures/                                # key plots exported from the notebooks
│   └── metrics/                                # result tables (CSV)
├── scripts/
│   └── download_nasa_data.py                   # fetches the 4 NASA cells into data/raw/
├── data/README.md                              # where the data comes from and where to put it
├── requirements.txt
└── LICENSE
```

The notebooks are the original Colab notebooks, kept with their outputs so every number and plot can be checked
on GitHub. Changes made so they run anywhere, top to bottom:

* Colab-only lines (`drive.mount`, `files.upload`) removed, Google Drive paths replaced with `../data/raw`, Colab metadata stripped, a short header cell added to each notebook.
* Three small fixes to the saved originals: two statements that had merged onto one line (05), a leftover cell containing only a variable name (02), and the MLP test script now loads the newest model trained in the same notebook instead of a hard-coded run name (03). The step-by-step
explanations in notebook 05 are in Arabic: I wrote them for myself while working through the pipeline.

## Setup

```bash
git clone https://github.com/bastoni962/battery-soh-estimation.git
cd battery-soh-estimation
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_nasa_data.py                    # or download by hand, see data/README.md
jupyter notebook notebooks/
```

The notebooks read the data from `data/raw/` (relative path `../data/raw`), so start Jupyter in the repository
and run each notebook from the `notebooks/` folder. Each notebook reads the `.mat` files itself, so they can be
run in any order. Generated CSVs, trained models and logs are written next to the data (`data/raw/`) or to
`outputs/`; both are ignored by git.

**Google Colab:** in a new notebook run `!git clone https://github.com/bastoni962/battery-soh-estimation.git`,
then `%cd battery-soh-estimation`, put the four `.mat` files into `data/raw/` (download script or upload), open
the notebook you want from `notebooks/` and run all cells.

## How AI tools were used

ChatGPT and Gemini wrote much of the code. I set the method and checked every result.

* **AI tools:** turned three copy-pasted per-cell scripts into one reusable pipeline; boilerplate for parsing the nested `.mat` files, plots and saving; learning curves, cycle-level metrics and permutation importance on request; fixed a grouping bug in the importance code.
* **Me:** chose the SOH target, the leave-one-battery-out test and the features; ran every step and read every number and plot; rejected results that looked too good; caught places where comments and code disagreed; wrote my own explanation for every code block.

## Next steps

* Train on cells that age further than 70 %, so the trees see the low range.
* Add a model that can extrapolate the fade trend, e.g. a physics-informed degradation term next to the trees.
* Test on other chemistries and temperatures (the NASA cells were cycled at room temperature).

## Citation of the data

B. Saha and K. Goebel (2007). *Battery Data Set*, NASA Prognostics Data Repository, NASA Ames Research Center,
Moffett Field, CA.

## Author

**Laith Bastoni** · B.Sc. Electrical Engineering ·
[laithbastoni.com](https://www.laithbastoni.com) · [LinkedIn](https://www.linkedin.com/in/laith-bastoni-76513824b)

Graduation project at the German Jordanian University (team of two). All code in this repository was written by Laith Bastoni.

Repository organised and documented with the help of Claude Code.

Code: [MIT License](LICENSE). The NASA data keeps its own terms.
