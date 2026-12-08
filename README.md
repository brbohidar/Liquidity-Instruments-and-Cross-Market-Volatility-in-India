# Liquidity Instruments and Cross-Market Volatility in India

**Do OMO and RBI Forward Operations Complement the LAF in Calming Markets?**

Replication package for the paper analyzing whether the Reserve Bank of India's Open Market Operations (OMO) and US-dollar forward operations reduce equity (India VIX) and government-bond volatility beyond what the Liquidity Adjustment Facility (LAF) achieves, testing whether their effect depends on global stress, geopolitical risk and the liquidity regime, and tracing their dynamic and tail effects over April 2015 to March 2026.

<!-- After the first Zenodo release, paste the DOI badge here, e.g.
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.XXXXXXX.svg)](https://doi.org/10.5281/zenodo.XXXXXXX) -->

---

## What this project does

The Reserve Bank of India manages rupee liquidity through the daily Liquidity Adjustment Facility (LAF), Open Market Operations (OMO) and its sale and purchase of US dollars. Using 132 monthly observations (April 2015 to March 2026), this project asks whether OMO and RBI forward operations lower **equity volatility (India VIX)** and **government-bond volatility (10-year G-sec)** beyond what the LAF achieves, and whether the effect depends on the state of the market.

The code:

- **Builds the dataset** from RBI's daily liquidity table (WSS Table 8) and RBI's monthly dollar sale/purchase table (DBIE Table 4). It splits the LAF into RBI's auctions (`LAF_auc`) and banks' standing-facility use (`LAF_std`), and scales every operation by the previous month's foreign exchange reserves.
- **Identifies regimes**: a two-state Markov-switching model of India VIX and a liquidity-deficit regime.
- **Estimates reaction functions** (when does RBI act?) and saves each instrument's unpredictable part ("surprise").
- **Tests average effects** (OLS with HAC errors, joint F-tests and minimum detectable effects) and **state dependence** (interactions with global stress, geopolitical risk, the liquidity regime, the post-SDF period and heavy dollar selling), plus a **Hansen threshold model**.
- **Traces dynamics** with state-dependent local projections, **tail effects** with quantile regression (block bootstrap), and **cross-market differences** with SUR.
- **Checks robustness** with 15 alternative specifications, and runs residual diagnostics, CUSUM and Quandt-Andrews break tests.
- Reports a VAR / Diebold-Yilmaz / TVP-VAR connectedness analysis as a descriptive appendix.

## Main findings (from the draft)

- On average, OMO and forward operations add no explanatory power for India VIX or bond volatility (joint p = 0.89 and 0.57). The tests had the power to detect moderate effects, and the null holds across the robustness specifications.
- The LAF works on bond volatility in two opposite directions. RBI's auction injections lower it, while bank borrowing at the standing facilities coincides with higher volatility.
- In stress months, operations coincide with *higher* volatility, consistent with RBI reacting to stress. Calming shows up where that reaction is weakest: below a Global VIX of about 16, and for surprise OMO purchases during global stress, which are followed by lower bond volatility two to three months later.

See `paper/` for the full draft.

## Repository structure

```
.
├── code/
│   ├── 00_utils/common.py                  shared settings, data loading, estimation helpers
│   ├── 01_data_construction/               build_final_dataset.py: raw files -> data/processed/final_dataset.xlsx
│   ├── 02_descriptives/                    one notebook per analysis step (see the table below)
│   ├── 03_stationarity/
│   ├── 04_regimes/
│   ├── 05_reaction_functions/
│   ├── 06_average_effects/
│   ├── 07_state_dependence/
│   ├── 08_local_projections/
│   ├── 09_quantile/
│   ├── 10_sur/
│   ├── 11_robustness_diagnostics/
│   ├── 12_appendix_connectedness/
│   ├── 13_summary_and_export/
│   └── run_all.py                          runs everything, start to finish
├── data/
│   ├── README.md                           data sources, links and the file names the code expects
│   ├── raw/                                put the downloaded source files here (not distributed); manual_inputs.csv
│   └── processed/                          final_dataset.xlsx/.csv built by step 01 (not distributed)
├── outputs/
│   ├── <step>/                             tables.xlsx and figures of each step
│   └── results_workbook.xlsx               every table of the dissertation in one workbook
├── paper/                                  draft dissertation, skeleton, equations
├── requirements.txt
├── CITATION.cff
├── LICENSE
└── README.md
```

### Which code produces which result

| Folder | Method | Dissertation exhibits |
|---|---|---|
| `01_data_construction` | Variable construction, accounting and sign checks (needs the raw files in `data/raw/`) | Table 4.1; build log in the `Checks` sheet of `data/processed/final_dataset.xlsx`, created when you run this step |
| `02_descriptives` | Summary statistics, correlations, time-series plots | Tables 4.2, 4.2b, 4.2c; Figure 4.1 |
| `03_stationarity` | ADF, KPSS, Zivot-Andrews | Table 4.3 |
| `04_regimes` | Markov switching on ln India VIX; liquidity regime | Table 6.0; Figure 6.1 |
| `05_reaction_functions` | Reaction functions of LAF_auc, OMO, FwdInt (H6) | Table 6.1 |
| `06_average_effects` | OLS-HAC average effects, joint F, minimum detectable effect (H1) | Table 6.2a-b |
| `07_state_dependence` | State interactions (H3-H5), main results, Hansen threshold, liquidity-regime checks | Tables 6.2, 6.3, 6.3b-e; Figure 6.1b |
| `08_local_projections` | State-dependent local projections of instrument surprises | Table 6.5; Figure 6.2 |
| `09_quantile` | Quantile regression with moving-block bootstrap | Table 6.6; Figure 6.3 |
| `10_sur` | SUR cross-equation tests (H2) | Table 6.4 |
| `11_robustness_diagnostics` | 15 robustness checks against the baseline; BG, BP, JB, VIF, CUSUM, Quandt-Andrews | Tables 7.1, 7.2; CUSUM figure |
| `12_appendix_connectedness` | VAR, Granger, Diebold-Yilmaz, TVP-VAR | Appendix A1-A3 |
| `13_summary_and_export` | Hypothesis scorecard; combined workbook | Findings scorecard; `outputs/results_workbook.xlsx` |

The tables and figures of steps 02-13 are already in `outputs/<step>/`, so you can inspect every result without the data. To regenerate them, first download the raw files (see [Data](#data)).

Steps 04 and 05 save the regime probability and the instrument surprises to `data/processed/derived_states.csv`, which steps 07 and 08 read. Run the steps in numerical order, or use `run_all.py`.

## Data

**The raw data are not included in this repository**, because the author does not have permission to redistribute them. All series are publicly available from their original publishers. **[`data/README.md`](data/README.md) lists every series with its source, link, unit and the exact file names the code expects.**

| Source | Series |
|---|---|
| RBI, Weekly Statistical Supplement Table 8 (via DBIE) | Daily liquidity operations: repo, reverse repo, VRR, VRRR, MSF, SDF, SLF, MSS, LTRO, TLTRO, OMO, net injection |
| RBI Bulletin Table 4 (via DBIE) | Monthly sale/purchase of US dollars by the RBI |
| RBI DBIE / FBIL | FX reserves, OMO, repo rate, USD/INR reference rate |
| NSE | India VIX |
| FRED | CBOE VIX (`VIXCLS`) |
| CCIL, *Rakshitra* monthly magazine | 10-year G-sec yield volatility (average monthly standard deviation) |
| CCIL | 10-year G-sec yield level |
| NSDL FPI Monitor | Net FPI equity and debt flows |
| Caldara and Iacoviello (2022) | Geopolitical Risk (GPR) index |

Sample: April 2015 to March 2026 (132 months). March 2015 (and two February 2015 values in `data/raw/manual_inputs.csv`) are used only for first lags and to scale April 2015.

**Construction rule** (decided before estimation, never changed by a test result): RBI operation flows are expressed as % of reserves at the end of the previous month; volatility and risk indices enter as natural logs in levels; prices and rates enter as first differences (USD/INR as 100 × Δln).

**Sign conventions:** `LAF_auc`, `LAF_std` and `OMO` are positive when RBI injects rupees. `FwdPos` and `FwdInt` are positive when RBI is a **net seller** of US dollars (rupees absorbed), and negative for net purchases.

Once built, `data/processed/final_dataset.xlsx` holds the variable definitions (`Codebook` sheet) and every build check (`Checks` sheet: row counts, the accounting identity of WSS Table 8, sign agreement of the forward series).

## Getting started

### Requirements

- Python 3.10 or newer
- The packages in `requirements.txt` (numpy, pandas, scipy, statsmodels, arch, matplotlib, seaborn, openpyxl, and Jupyter to run the notebooks)

```bash
git clone https://github.com/brbohidar/Liquidity-Instruments-and-Cross-Market-Volatility-in-India.git
cd Liquidity-Instruments-and-Cross-Market-Volatility-in-India
pip install -r requirements.txt
```

Then download the raw files into `data/raw/` as described in [`data/README.md`](data/README.md).

### Reproduce everything

```bash
python code/run_all.py            # full run with 1,000-draw bootstraps (a few minutes)
python code/run_all.py --quick    # dry run in about a minute with small bootstraps (numbers not final)
```

This rebuilds `data/processed/final_dataset.xlsx` from the raw files, runs every notebook in order (saving their outputs), and writes `outputs/results_workbook.xlsx`.

### Run one step

```bash
python code/01_data_construction/build_final_dataset.py
jupyter notebook code/06_average_effects/06_average_effects.ipynb
```

All paths are relative to the repository, so nothing needs editing. Optional environment variables: `DISS_QUICK=1` (small bootstraps), `DISS_DEFICIT_VAR=DeficitFull` or `DeficitTot` (alternative liquidity-regime definitions).

### Reproducibility

- The random seed is fixed at 42 for every bootstrap and Markov start.
- HAC (Newey-West) standard errors use 4 lags throughout.
- Rebuilding the dataset from the raw files reproduces the dataset used for the dissertation exactly (all 73 variables, all 134 months).
- No API keys are needed. The code reads only the files in `data/raw/`.
- Rebuilt from the documented sources, the pipeline reproduces the author's results workbook (all 3,554 cells, tolerance 1e-5).

## Where to get help

Open an [issue](https://github.com/brbohidar/Liquidity-Instruments-and-Cross-Market-Volatility-in-India/issues) on this repository. Please include the step (folder) name, the command you ran, the error message, and your Python and package versions (`pip freeze`).

## Who maintains this project

**Bhagya Ranjan Bohidar**, M.Sc. Economics (2025-2027), XIM University, Bhubaneswar.
Supervisor: **Prof. Golaka C. Nath**.

## Citation

If you use this code or data, please cite it as below (GitHub's "Cite this repository" button uses `CITATION.cff`):

> Bohidar, B. R. (2026). *Liquidity Instruments and Cross-Market Volatility in India: Do OMO and RBI Forward Operations Complement the LAF in Calming Markets?* Replication package, M.Sc. Economics dissertation, XIM University, Bhubaneswar. https://github.com/brbohidar/Liquidity-Instruments-and-Cross-Market-Volatility-in-India

## License

- **Code** (`code/`): MIT License, see `LICENSE`.
- **Outputs and the dissertation draft** (`outputs/`, `paper/Dissertation_Draft_*`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Data:** not distributed. The underlying series remain subject to the terms of their original publishers (RBI, NSE, FRED, NSDL, CCIL, FBIL, GPR index).
- **Dissertation skeleton** (`paper/Dissertation_Skeleton_*`): © Bhagya Ranjan Bohidar (author), prepared under the supervision of Prof. Golaka C. Nath; CC BY 4.0.
- **Equations** (`paper/Dissertation_Equations.docx`): © Prof. Golaka C. Nath, included with permission for reference only.
