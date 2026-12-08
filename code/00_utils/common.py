"""
common.py - shared configuration, data loading and estimation helpers.

Every analysis notebook in code/02_... to code/13_... starts with
    from common import *
    start("<step folder name>")
and ends with
    finish()
which writes that step's tables to outputs/<step>/tables.xlsx. Figures go to outputs/<step>/.

The code below is the set-up part of the original single notebook (Dissertation_Final.ipynb),
unchanged except that paths are now relative to the repository.
"""
import os, json, warnings, math
from IPython.display import display
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from scipy.stats import chi2, norm, ncf, f as fdist, t as tdist
from scipy.optimize import brentq
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, kpss
from statsmodels.tsa.api import VAR
from statsmodels.regression.quantile_regression import QuantReg
from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
from statsmodels.stats.diagnostic import acorr_breusch_godfrey, het_breuschpagan, breaks_cusumolsresid
from statsmodels.stats.stattools import jarque_bera as jb_test
from statsmodels.stats.outliers_influence import variance_inflation_factor
from arch.unitroot import ZivotAndrews
warnings.filterwarnings("ignore")
SEED = 42
np.random.seed(SEED)

# ------------------------------------------------------------------ PATHS (repository-relative) ------
REPO_ROOT   = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DATA_DIR    = os.environ.get("DISS_DATA_DIR",    os.path.join(REPO_ROOT, "data", "processed"))   # folder that contains the final dataset
FINAL_FILE  = os.environ.get("DISS_FINAL_FILE",  "final_dataset.xlsx")                            # "final_dataset.xlsx" (sheet "Final") or "final_dataset.csv"
OUTPUTS_DIR = os.environ.get("DISS_OUTPUTS_DIR", os.path.join(REPO_ROOT, "outputs"))              # each step writes to outputs/<step>/
RESULTS_DIR = OUTPUTS_DIR                                                                         # reset per step by start()
QUICK = os.environ.get("DISS_QUICK", "0") == "1"      # True = small bootstraps for a dry run; False for the final numbers
DEFICIT_VAR = os.environ.get("DISS_DEFICIT_VAR", "Deficit")   # "Deficit" (skeleton: LAF_auc > 0 from Feb 2020) | "DeficitFull" | "DeficitTot"
STATES_FILE = os.path.join(DATA_DIR, "derived_states.csv")   # P_high / Phigh_dummy (step 04) and e_* surprises (step 05), shared with later steps
# ------------------------------------------------------------------------------------

DATA_FILE = os.path.join(DATA_DIR, FINAL_FILE)
S0, S1 = "2015-04-01", "2026-03-01"          # estimation sample (132 months)
HAC_LAGS, ALPHA, POWER, MDE_SMALL = 4, 0.05, 0.80, 0.50
QR_TAUS, QR_B, QR_BLOCK = [0.10, 0.25, 0.50, 0.75, 0.90], (60 if QUICK else 1000), 6
HANSEN_B, QA_B, LP_H = (99 if QUICK else 1000), (49 if QUICK else 199), 6
sns.set_style("whitegrid"); plt.rcParams["figure.dpi"] = 110
pd.set_option("display.float_format", lambda x: f"{x:,.4f}", "display.width", 200, "display.max_columns", 60)

TABLES = {}
def keep(name, df, show=True):
    TABLES[name] = df
    if show: display(df)
def savefig(name):
    plt.savefig(os.path.join(RESULTS_DIR, name), dpi=200, bbox_inches="tight")
print("QUICK mode:", QUICK, "| results ->", os.path.relpath(RESULTS_DIR, REPO_ROOT))

# ------------------------------------------------------------------ LOAD ------
assert os.path.exists(DATA_FILE), f"{FINAL_FILE} not found in {DATA_DIR} - run build_final_dataset.py first and set DATA_DIR / FINAL_FILE."
if DATA_FILE.lower().endswith((".xlsx", ".xls")):
    xl_ = pd.ExcelFile(DATA_FILE); DF = xl_.parse("Final" if "Final" in xl_.sheet_names else xl_.sheet_names[0])
else:
    for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):          # Excel re-saves CSVs as cp1252
        try: DF = pd.read_csv(DATA_FILE, encoding=enc); break
        except UnicodeDecodeError: continue
DF = DF.dropna(subset=["Date"])
DF["Date"] = (pd.to_datetime(DF["Date"]) if pd.api.types.is_datetime64_any_dtype(DF["Date"]) else pd.to_datetime(DF["Date"].astype(str).str[:7] + "-01"))
DF["Date"] = DF["Date"].dt.to_period("M").dt.to_timestamp()
DF = DF.set_index("Date").sort_index()
# Full-sample deficit definitions: derived here from LAF_auc and LAF_std if the dataset file does not already hold them
# (the sign is unaffected by the common scaling by lagged reserves, so this equals the build-script version).
if "DeficitFull" not in DF.columns:
    DF["DeficitFull"] = np.where(DF["LAF_auc"].notna(), (DF["LAF_auc"] > 0).astype(float), np.nan); print("DeficitFull derived in the notebook (not in the dataset file).")
if "DeficitTot" not in DF.columns:
    DF["DeficitTot"] = np.where(DF["LAF_auc"].notna() & DF["LAF_std"].notna(), ((DF["LAF_auc"] / DF.index.days_in_month + DF["LAF_std"]) > 0).astype(float), np.nan); print("DeficitTot derived in the notebook (not in the dataset file).")
# ---- FX variable, built here from the rupee-crore series (professor's sign: net US$ SALES +, net PURCHASES -)
#   FwdPos  = net of RBI sale and purchase of US$, Rs crore (from the RBI DBIE Table 4 file, via build_final_dataset.py)
#   FwdInt  = FwdPos(t) / Reserves_cr(t-1) x 100   (intensity: % of the previous month-end reserves, both in Rs crore)
assert "FwdPos" in DF.columns and "Reserves_cr" in DF.columns, ("The dataset file has no 'FwdPos' column (net sale/purchase in Rs crore). "
    "It was made by an older build script - rerun the new build_final_dataset.py with the RBI Table 4 xlsx in the input folder.")
_fwdint_file = DF["FwdInt"].copy() if "FwdInt" in DF.columns else None
DF["FwdInt"] = DF["FwdPos"] / DF["Reserves_cr"].shift(1) * 100
DF["FwdInt_l1"] = DF["FwdInt"].shift(1)
DF["FwdPos_lcr"] = DF["FwdPos"] / 1e5                                    # Rs lakh crore, for the unscaled robustness row
if _fwdint_file is not None:
    _gap = float((DF["FwdInt"] - _fwdint_file).loc[S0:S1].abs().max())
    assert _gap < 1e-6, (f"FwdInt in the dataset file differs from FwdPos / Reserves_cr(t-1) x 100 by up to {_gap:.4f}: "
                         "the file is from an older build (outstanding-position FwdInt). Rerun the new build_final_dataset.py.")
DF["lnGVIX_c"] = DF["lnGVIX"] - DF.loc[S0:S1, "lnGVIX"].mean()          # centred, for the continuous-interaction check
D = DF.loc[S0:S1].copy()                                                 # estimation sample
need = ["LAF_auc","LAF_std","OMO","FwdInt","FII","FII_t","lnVIX","lnBV","lnGVIX","lnGPR","dINR","dRepo","dG10Y",
        "ModSell","HighGVIX","HighGPR","HighGVIX_p90","HighGPR_p90","COVID","PostSDF","WAR","SwapEvent",
        "FwdPos","Reserves_cr","FwdInt_z","LAF_auc_wins","LAF_std_wins","OMO_wins","FwdInt_wins","LAF_auc_slog","LAF_std_slog","OMO_slog","FwdInt_slog",
        "lnVIX_l1","lnBV_l1","dINR_l1","LAF_std_l1","LAF_auc_l1","OMO_l1","FwdInt_l1","Flag_Mar2026"]
need.append(DEFICIT_VAR)
missing = [c for c in need if c not in DF.columns]
assert not missing, f"columns missing from the dataset file ({FINAL_FILE}): {missing} - rerun build_final_dataset.py and use its new output"
print("Estimation sample:", D.index.min().strftime("%Y-%m"), "to", D.index.max().strftime("%Y-%m"), "| months:", len(D))
print("Months with all core variables and lags:", int(D[["LAF_auc","LAF_std","OMO","FwdInt","FII","lnVIX_l1","lnBV_l1","dINR","dRepo","dG10Y"]].dropna().shape[0]))
print(f"{DEFICIT_VAR} defined from:", DF[DEFICIT_VAR].first_valid_index().strftime("%Y-%m"), "| ModSell defined from:", DF["ModSell"].first_valid_index().strftime("%Y-%m"))

try:
    if DATA_FILE.lower().endswith((".xlsx", ".xls")):
        _ck = pd.read_excel(DATA_FILE, sheet_name="Checks")
        print("\nBuild checks on the forward variable:"); display(_ck[_ck["Check"].astype(str).str.contains("FwdPos|FwdInt|Fwd", regex=True)])
except Exception as _e:
    print("(No 'Checks' sheet found in the dataset file; skipped.)")
print(f"FwdPos (Rs crore, sales +) and FwdInt (% of lagged reserves): {D['FwdInt'].notna().sum()} sample months")
print("Sign convention: FwdInt > 0 = net RBI US$ SALES (OTC segment) (rupee liquidity absorbed); FwdInt < 0 = net purchases. LAF_auc and OMO are > 0 for injection.")
print("Share of sample months with net US$ sales:", round(float((D["FwdInt"] > 0).mean()), 2), "| mean FwdInt:", round(float(D["FwdInt"].mean()), 3))

# ---------------- shared definitions ----------------
DESC    = ["LAF_auc","LAF_std","OMO","FwdInt","FII","lnVIX","lnBV","lnGVIX","lnGPR","dINR","dRepo","dG10Y"]   # series described and tested in Step 1
INSTR   = ["LAF_auc", "OMO", "FwdInt"]
X_CTRL  = ["lnGVIX", "lnGPR", "dINR", "dRepo", "dG10Y", "FII"]          # plus LAF_std (see build())
DUMS    = ["COVID", "PostSDF", "WAR"]
BASE    = dict(laf="LAF_auc", omo="OMO", fwd="FwdInt", std="LAF_std")
LABEL   = {"const":"Constant","Y_L1":"Lagged dependent","LAF_auc":"LAF_auc","OMO":"OMO","FwdInt":"FwdInt","INT":"Instrument x state",
           "lnGVIX":"ln Global VIX","lnGPR":"ln GPR","dINR":"dINR","dRepo":"dRepo","dG10Y":"dG10Y","FII":"FII (t-1)","LAF_std":"LAF_std",
           "COVID":"COVID","PostSDF":"PostSDF","WAR":"WAR"}
STAR = lambda p: "***" if p < .01 else "**" if p < .05 else "*" if p < .10 else ""

# ------------------------------------------------------------------ CORE HELPERS ------
def ols_hac(y, X, lags=HAC_LAGS):
    Xc = sm.add_constant(X, has_constant="add")
    return sm.OLS(y, Xc).fit(cov_type="HAC", cov_kwds={"maxlags": lags}, use_t=True)

def wald(res, rows):
    # rows: list of {name: weight}; H0: each weighted sum = 0. Returns (F, p) from the HAC covariance.
    names = list(res.params.index); R = np.zeros((len(rows), len(names)))
    for i, r in enumerate(rows):
        for n, w in r.items(): R[i, names.index(n)] = w
    w_ = res.wald_test(R, use_f=True)
    return float(np.squeeze(w_.statistic)), float(np.squeeze(w_.pvalue))

def build(dep, S=None, inst=None, spec=None, ylags=1, extra=(), mask=None, drop=None):
    # Equation (2) when S is None; equation (3) when S is given (inst = 'fwd' or 'omo' is the instrument that is interacted with S).
    spec = {**BASE, **(spec or {})}
    y = DF[dep]; cols = {}
    for k in range(1, ylags + 1): cols[f"Y_L{k}"] = y.shift(k)
    for key in ("laf", "omo", "fwd"): cols[spec[key]] = DF[spec[key]]
    for c in X_CTRL: cols[c] = DF[c]
    cols[spec["std"]] = DF[spec["std"]]
    dums = [d for d in DUMS if not (S == "PostSDF" and d == "PostSDF")]
    for d in dums: cols[d] = DF[d]
    for e in extra: cols[e] = DF[e]
    if S is not None:
        if S != "lnGVIX_c": cols[S] = DF[S]            # centred lnGVIX is collinear with the lnGVIX control
        cols["INT"] = DF[spec[inst]] * DF[S]
    X = pd.DataFrame(cols)
    dd = pd.concat([y.rename("y"), X], axis=1).loc[S0:S1].dropna()
    if mask is not None: dd = dd[mask(dd.index)]
    if drop is not None: dd = dd.drop(index=[d for d in pd.to_datetime(drop) if d in dd.index])
    use = [c for c in X.columns if dd[c].std() > 0]    # constant columns (e.g. COVID in a sub-sample) are dropped
    res = ols_hac(dd["y"], dd[use])
    return res, dd, use, spec

def mde_block(res, dd, names):
    df = int(res.df_resid); tc = tdist.ppf(1 - ALPHA / 2, df) + tdist.ppf(POWER, df); sy = dd["y"].std()
    ind = {n: tc * res.bse[n] * dd[n].std() / sy for n in names}                  # MDE per +1 s.d. of x, in s.d. of Y
    V = res.cov_params().loc[names, names].values; c = np.array([sy / dd[n].std() for n in names])
    q = len(names); Fc = fdist.ppf(1 - ALPHA, q, df)
    lam = brentq(lambda l: 1 - ncf.cdf(Fc, q, df, l) - POWER, 1e-6, 5000)        # non-centrality giving 80% power
    joint = math.sqrt(lam / float(c @ np.linalg.solve(V, c)))                     # smallest common effect (s.d. of Y per +1 s.d. of x)
    return ind, joint

def term_row(res, dd, n):
    return dict(coef=res.params[n], se=res.bse[n], t=res.tvalues[n], p=res.pvalues[n], per_sd=res.params[n] * dd[n].std() if n in dd else np.nan)

# ------------------------------------------------------------------ STEP HANDLING (added for the split notebooks) ------
def _merge_states():
    """Add the regime probability (step 04) and the instrument surprises (step 05) saved by earlier steps."""
    global D
    if os.path.exists(STATES_FILE):
        st = pd.read_csv(STATES_FILE, parse_dates=["Date"]).set_index("Date")
        for c in st.columns: DF[c] = st[c]
    D = DF.loc[S0:S1].copy()

def save_states(cols):
    """Save columns of DF that later steps need (written to data/processed/derived_states.csv)."""
    st = pd.read_csv(STATES_FILE, parse_dates=["Date"]).set_index("Date") if os.path.exists(STATES_FILE) else pd.DataFrame(index=DF.index)
    for c in cols: st[c] = DF[c]
    st.index.name = "Date"; st.reindex(DF.index).rename_axis("Date").to_csv(STATES_FILE)

def require_states(cols):
    miss = [c for c in cols if c not in DF.columns]
    assert not miss, f"{miss} not found - run the earlier steps first (04_regimes, 05_reaction_functions) or use run_all.py"

def start(step):
    """Point figures and tables at outputs/<step>/ and clear the table list."""
    global RESULTS_DIR, STEP
    STEP = step; RESULTS_DIR = os.path.join(OUTPUTS_DIR, step); os.makedirs(RESULTS_DIR, exist_ok=True); TABLES.clear()
    print("QUICK mode:", QUICK, "| results ->", os.path.relpath(RESULTS_DIR, REPO_ROOT))

def finish():
    """Write this step's tables to outputs/<step>/tables.xlsx (one sheet per table)."""
    if not TABLES: return
    path = os.path.join(RESULTS_DIR, "tables.xlsx")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for nm, fr in TABLES.items():
            fr = fr.copy()
            if isinstance(fr.index, pd.MultiIndex) or fr.index.name is not None: fr = fr.reset_index()
            fr.to_excel(xw, sheet_name=nm[:31], index=False)
    print("Tables written:", os.path.relpath(path, REPO_ROOT), "|", list(TABLES))

def load_tables(step):
    """Read the tables another step wrote (dict of DataFrames)."""
    return pd.read_excel(os.path.join(OUTPUTS_DIR, step, "tables.xlsx"), sheet_name=None)

STEP = None
_merge_states()
