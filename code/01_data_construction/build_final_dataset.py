"""
build_final_dataset.py
Builds the final monthly analysis dataset for the dissertation
"State-Dependent and Tail Effects of RBI Liquidity Operations" (Apr 2015 - Mar 2026).

Implements the uniform rule in Dissertation_Skeleton_Data_and_Methodology (4 Nov 2026):
  * RBI operation flows      -> % of reserves at end of previous month (undifferenced)
  * Volatility/risk indices  -> natural logs, in levels
  * Prices and rates         -> first differences (USD/INR = 100 x d ln)
No variable is transformed according to a unit-root verdict.

Inputs (folders set by INPUT_DIR / OUTPUT_DIR in CONFIG):
  1. Dataset_new.xlsx  (sheet Dataset1)           monthly series
  2. WSS Table 8 xlsx                              daily RBI liquidity operations
  3. manual_inputs.csv  (optional)                 hand-collected values (March 2015 etc.)
  4. LAF_outstanding_monthly.csv (optional)        outstanding net LAF position, collected from RBI

Outputs:
  final_dataset.xlsx (sheets: Final, Codebook, Checks, WSS_monthly) and final_dataset.csv
Seed fixed at 42 for any later stochastic step.
"""
import os
import numpy as np
import pandas as pd

np.random.seed(42)

# ----------------------------------------------------------------------------- CONFIG
# Paths are relative to the repository, so the script runs unchanged on any computer.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
INPUT_DIR = os.environ.get("DISS_RAW_DIR", os.path.join(REPO_ROOT, "data", "raw"))             # raw inputs
OUTPUT_DIR = os.environ.get("DISS_DATA_DIR", os.path.join(REPO_ROOT, "data", "processed"))     # final_dataset.xlsx / .csv

# File names inside INPUT_DIR (change only if your files are named differently)
DATASET_FILE = "Dataset_new.xlsx"
DATASET_SHEET = "Dataset1"
WSS_FILE = "WSS_Table_No__08___Liquidity_Operations_by_RBI.xlsx"
MANUAL_FILE = "manual_inputs.csv"                  # optional, looked for in INPUT_DIR
LAF_OUT_FILE = "LAF_outstanding_monthly.csv"       # optional, looked for in INPUT_DIR
FX_XLSX_FILE = "RBIB_Table_No._04___Sale_Purchase_of_U.S._Dollar_by_the_RBI.xlsx"   # RBI DBIE download (Table 4), looked for in INPUT_DIR. Used first if present.
FX_OPS_FILE = "rbi_fx_ops_monthly.csv"            # fallback if the xlsx is absent: columns Date, Purchase_usd_mn, Sale_usd_mn, NetINR_cr

CONFIG = dict(
    dataset_path=os.path.join(INPUT_DIR, DATASET_FILE),
    dataset_sheet=DATASET_SHEET,
    wss_path=os.path.join(INPUT_DIR, WSS_FILE),
    manual_path=os.path.join(INPUT_DIR, MANUAL_FILE),
    laf_out_path=os.path.join(INPUT_DIR, LAF_OUT_FILE),
    fx_ops_path=os.path.join(INPUT_DIR, FX_OPS_FILE),
    fx_xlsx_path=os.path.join(INPUT_DIR, FX_XLSX_FILE),
    out_dir=OUTPUT_DIR,
    sample_start="2015-04-01",
    sample_end="2026-03-01",
    sdf_date="2022-04-08",          # fixed-rate windows bank-initiated before this date
    deficit_from="2020-02-01",      # Deficit dummy used only from the Feb 2020 framework
    median_window=36,               # FwdDev baseline: rolling median, months
    median_min_periods=12,          # ASSUMPTION (not in skeleton): need >= 12 months for the median
    modsell_cut=0.5,                # ModSell = 1 if FwdDev > +0.5 pp (unusually heavy net RBI US$ SALES, rupee absorbed)
    high_pct=(0.75, 0.90),          # stress thresholds (main, robustness)
    winsor=(0.01, 0.99),            # robustness only
)

WSS_COLS = ["Date", "Repo", "RevRepo", "VRR", "VRRR", "MSF", "SDF", "SLF", "MSS",
            "OMO_sale", "OMO_pur", "LTRO", "TLTRO", "SLF_MF", "SLS_NBFC",
            "SLTRO_SFB", "SpRevRepo", "Net"]

RENAME = {"GlobalVix_avg_m": "GlobalVIX_avg_m"}


# ----------------------------------------------------------------------------- helpers
def slog(x):
    """Signed log: sign(x) * ln(1+|x|). Robustness only."""
    return np.sign(x) * np.log1p(np.abs(x))


def winsorise(s, lo, hi):
    a, b = s.quantile(lo), s.quantile(hi)
    return s.clip(a, b)


def load_wss8(path, sdf_date=None):
    """RBI WSS Table 8 (daily, Rs crore). Columns are named by position."""
    raw = pd.read_excel(path, header=None)
    mask = raw.apply(lambda col: col.astype(str).str.strip().eq("Date"))
    r, c = np.argwhere(mask.values)[0]                 # location of the 'Date' header cell
    w = raw.iloc[r + 1:, c:c + len(WSS_COLS)].copy()
    assert w.shape[1] == len(WSS_COLS), f"Expected {len(WSS_COLS)} columns, got {w.shape[1]}"
    w.columns = WSS_COLS
    w["Date"] = pd.to_datetime(w["Date"], errors="coerce")
    w = w.dropna(subset=["Date"]).set_index("Date").sort_index()
    w = w.replace("-", 0).apply(pd.to_numeric, errors="coerce").fillna(0)
    return w


def wss_to_monthly(w, sdf_date):
    pre = w.index < sdf_date
    fixed = w.Repo - w.RevRepo
    auc = (w.VRR - w.VRRR + w.LTRO + w.TLTRO + w.SLF_MF + w.SLS_NBFC + w.SLTRO_SFB
           - w.MSS - w.SpRevRepo + fixed.where(~pre, 0))
    std = w.MSF + w.SLF - w.SDF + fixed.where(pre, 0)
    omo = w.OMO_pur - w.OMO_sale
    m_std = std.resample("MS").sum()
    out = pd.DataFrame({
        "LAF_auc_cr": auc.resample("MS").sum(),
        "LAF_std_cr": m_std / m_std.index.days_in_month,     # per calendar day
        "OMO_wss_cr": omo.resample("MS").sum(),
        "Net_wss_cr": w.Net.resample("MS").sum(),
        "wss_days": w.Net.resample("MS").count(),
    })
    # identity check: Net = auc + std + OMO (daily). Residual should be ~0.
    out["identity_resid"] = out["Net_wss_cr"] - (auc.resample("MS").sum() + m_std
                                                 + out["OMO_wss_cr"])
    return out


# ----------------------------------------------------------------------------- load
cfg = CONFIG
os.makedirs(cfg["out_dir"], exist_ok=True)
checks = []          # (check, result, status)


def log(name, result, ok=True):
    checks.append((name, str(result), "OK" if ok else "REVIEW"))


d = pd.read_excel(cfg["dataset_path"], sheet_name=cfg["dataset_sheet"]).rename(columns=RENAME)
d["Date"] = pd.to_datetime(d["Date"])
n_undated = int(d["Date"].isna().sum())
d = d.dropna(subset=["Date"]).copy()
d["Date"] = d["Date"].dt.to_period("M").dt.to_timestamp()
d = d.set_index("Date").sort_index()
n_after = int((d.index > cfg["sample_end"]).sum())
d = d.loc[:cfg["sample_end"]]                # months after the sample end are not used (keeps winsorisation quantiles on the sample)
log("Undated rows dropped (skeleton cleaning step 1)", n_undated, True)
log("Rows after the sample end dropped", n_after, True)
log("Monthly rows kept (Mar 2015 + Apr 2015..Mar 2026 = 133; more only if pre-sample months were added)", len(d), len(d) >= 133)
log("Duplicate months", int(d.index.duplicated().sum()), d.index.duplicated().sum() == 0)

# manual inputs (hand-collected): columns Date, Variable, Value, Source
if os.path.exists(cfg["manual_path"]):
    mi = pd.read_csv(cfg["manual_path"])
    mi = mi.dropna(subset=["Value"])
    for _, row in mi.iterrows():
        dt = pd.to_datetime(row["Date"]).to_period("M").to_timestamp()
        val = float(row["Value"])
        d.loc[dt, row["Variable"]] = val
    d = d.sort_index()                       # a manual row may add an earlier month (e.g. Feb 2015)
    log("Manual inputs applied", len(mi), True)
else:
    log("Manual inputs file", "not found", False)

w = load_wss8(cfg["wss_path"], cfg["sdf_date"])
wm = wss_to_monthly(w, cfg["sdf_date"])
log("WSS daily range", f"{w.index.min().date()} to {w.index.max().date()} ({len(w)} rows)")
log("WSS identity Net = LAF_auc + LAF_std + OMO (max abs monthly residual, Rs cr)",
    round(float(wm.identity_resid.abs().max()), 4), wm.identity_resid.abs().max() < 1)

df = d.join(wm[["LAF_auc_cr", "LAF_std_cr", "OMO_wss_cr"]], how="left")
log("OMO_net_m (dataset) vs OMO from WSS: max abs diff over sample, Rs cr",
    round(float((df.OMO_net_m - df.OMO_wss_cr).loc[cfg["sample_start"]:].abs().max()), 2),
    True)

# ----------------------------------------------------------------------------- construction
res_l = df["Reserves_cr"].shift(1)                                   # Reserves(t-1), Rs crore
df["Reserves_usd_mn"] = df["Reserves_cr"] * 10 / df["USDINR_end"]    # end-month, US$ mn
res_usd_l = df["Reserves_usd_mn"].shift(1)

# RBI operation flows -> % of lagged reserves
df["LAF_auc"] = df["LAF_auc_cr"] / res_l * 100
df["LAF_std"] = df["LAF_std_cr"] / res_l * 100
df["OMO"] = df["OMO_net_m"] / res_l * 100
# ---- RBI US$ operations: monthly FLOWS from the RBI Bulletin table "Sale/Purchase of U.S. Dollar by the RBI" (OTC segment).
# The outstanding net forward position is NOT used (professor, Nov 2026). Bulletin rows used:
#   1.1 Purchase (+) and 1.2 Sale (-) in US$ mn, and row 2 = rupee equivalent of the NET at contract rate (Rs CRORES in current Bulletin tables; purchase +).
# SIGN CONVENTION (professor): net SALES positive (selling US$ absorbs rupees), net PURCHASES negative (rupee injected).
FX_COLS = ["Purchase_usd_mn", "Sale_usd_mn", "NetINR_cr"]
for _c in FX_COLS: df[_c] = np.nan
FWD_SOURCE = "NOT AVAILABLE (neither the RBI Table 4 xlsx nor rbi_fx_ops_monthly.csv found in INPUT_DIR)"
fx = None
if os.path.exists(cfg["fx_xlsx_path"]):
    # RBI DBIE export, first sheet (OTC segment). Columns by position: 2 = month-end date, 3 = net US$ mn, 4 = purchase, 5 = sale, 6 = Rs crore equivalent.
    _r = pd.read_excel(cfg["fx_xlsx_path"], sheet_name=0, header=None)
    _hdr = " ".join(str(v) for v in _r.iloc[:6].values.ravel())
    assert "Purchase" in _hdr and "Sale" in _hdr and "Crore" in _hdr, "RBI Table 4 xlsx: layout not recognised (expected Purchase / Sale / Rs Crores columns)"
    _r = _r.iloc[:, [2, 4, 5, 6]]; _r.columns = ["Date"] + FX_COLS
    _r["Date"] = pd.to_datetime(_r["Date"], errors="coerce"); _r = _r.dropna(subset=["Date"])
    for _c in FX_COLS: _r[_c] = pd.to_numeric(_r[_c].replace("-", 0), errors="coerce")     # "-" in the RBI file means nil
    _r["Date"] = _r["Date"].dt.to_period("M").dt.to_timestamp()
    fx = _r.drop_duplicates("Date").set_index("Date").sort_index()
    FWD_SOURCE = "RBI DBIE Table 4 xlsx: monthly Purchase and Sale of US$ (flows)"
elif os.path.exists(cfg["fx_ops_path"]):
    fx = pd.read_csv(cfg["fx_ops_path"]).dropna(subset=["Date"])
    fx["Date"] = pd.to_datetime(fx["Date"].astype(str).str[:7] + "-01")
    fx = fx.set_index("Date")
    if "NetINR_cr" not in fx.columns and "NetINR_bn" in fx.columns:      # old-style file: Rs billion -> crore
        fx["NetINR_cr"] = pd.to_numeric(fx["NetINR_bn"], errors="coerce") * 100
    for _c in FX_COLS:
        if _c not in fx.columns: fx[_c] = np.nan
    fx = fx[FX_COLS].apply(pd.to_numeric, errors="coerce")
    FWD_SOURCE = "rbi_fx_ops_monthly.csv: monthly Purchase and Sale of US$ (flows)"
if fx is not None:
    df = df.drop(columns=FX_COLS).join(fx[FX_COLS], how="left")
df["FwdPos_usd_mn"] = df["Sale_usd_mn"].abs() - df["Purchase_usd_mn"].abs()          # US$ mn, sales +
df = df.drop(columns=[c for c in ["FwdPos_cr", "FwdPos"] if c in df.columns])   # old outstanding-position columns from the previous dataset: not used any more
df["FwdPos"] = -df["NetINR_cr"]                                    # FwdPos = NET of sale and purchase, Rs crore, sales + / purchases -
FWD_FALLBACK_MONTHS = 0   # no USD/INR fallback: a blank rupee value stays missing
df["FwdInt"] = df["FwdPos"] / res_l * 100          # skeleton rule for RBI operation flows: % of Reserves(t-1), Rs crore
df["FwdInt_usdscaled"] = df["FwdPos_usd_mn"] / res_usd_l * 100   # same flow scaled in US$ terms (cross-check)
df["FII_t"] = (df["FII_Eq_cr"] + df["FII_Debt_cr"]) / res_l * 100
df["FII"] = df["FII_t"].shift(1)                                     # enters at t-1

# liquidity regime (Nath 2015), only from Feb 2020
df["Deficit"] = np.where(df.index >= cfg["deficit_from"], (df["LAF_auc"] > 0).astype(float), np.nan)
# Full-sample alternatives (for sensitivity; the skeleton uses Deficit from Feb 2020 only)
df["LAF_tot_pd_cr"] = df["LAF_auc_cr"] / df.index.days_in_month + df["LAF_std_cr"]          # total LAF position per calendar day (+ = injection); Rev Repo before 8 Apr 2022 and SDF after are both absorption
df["DeficitFull"] = np.where(df["LAF_auc"].notna(), (df["LAF_auc"] > 0).astype(float), np.nan)   # same sign rule as Deficit, all months
df["DeficitTot"] = np.where(df["LAF_auc"].notna(), (df["LAF_tot_pd_cr"] > 0).astype(float), np.nan)  # total LAF per day > 0

# proposal's active-moderation measure
df["FwdMed36"] = df["FwdInt"].rolling(cfg["median_window"], min_periods=cfg["median_min_periods"]).median()
df["FwdDev"] = df["FwdInt"] - df["FwdMed36"]
df["ModSell"] = np.where(df["FwdDev"].notna(), (df["FwdDev"] > cfg["modsell_cut"]).astype(float), np.nan)

df["SwapEvent"] = (df["FXSwap_net_m"].fillna(0) != 0).astype(int)

# volatility / risk indices -> logs (levels)
df["lnVIX"] = np.log(df["IndiaVIX_avg_m"])
df["lnBV"] = np.log(df["BondVol_m"])
df["lnGVIX"] = np.log(df["GlobalVIX_avg_m"])
df["lnGPR"] = np.log(df["GPR_m"])

# prices and rates -> first differences
df["dINR"] = 100 * np.log(df["USDINR_avg"]).diff()
df["dRepo"] = df["Repo_rate_m"].diff()
df["dG10Y"] = df["BondYield_avg_m"].diff()

# stress regimes: thresholds from the estimation sample only
est = df.loc[cfg["sample_start"]:cfg["sample_end"]]
for p in cfg["high_pct"]:
    tag = f"{int(p * 100)}"
    df[f"HighGVIX_p{tag}"] = (df["lnGVIX"] > est["lnGVIX"].quantile(p)).astype(int)
    df[f"HighGPR_p{tag}"] = (df["lnGPR"] > est["lnGPR"].quantile(p)).astype(int)
df["HighGVIX"] = df["HighGVIX_p75"]
df["HighGPR"] = df["HighGPR_p75"]

# break dummies and flags
idx = df.index
df["COVID"] = ((idx >= "2020-03-01") & (idx <= "2020-12-01")).astype(int)
df["PostSDF"] = (idx >= "2022-04-01").astype(int)
df["WAR"] = ((idx >= "2022-02-01") & (idx <= "2022-06-01")).astype(int)
df["Flag_Mar2026"] = (idx == "2026-03-01").astype(int)
df["in_sample"] = ((idx >= cfg["sample_start"]) & (idx <= cfg["sample_end"])).astype(int)

# lags used by Steps 3-8
for c in ["lnVIX", "lnBV", "dINR", "LAF_std", "LAF_auc", "OMO", "FwdInt"]:
    df[f"{c}_l1"] = df[c].shift(1)

# optional outstanding LAF position (collected from RBI)
if os.path.exists(cfg["laf_out_path"]):
    lo = pd.read_csv(cfg["laf_out_path"], parse_dates=["Date"])
    lo["Date"] = lo["Date"].dt.to_period("M").dt.to_timestamp()
    lo = lo.set_index("Date")
    df = df.join(lo[["LAF_out_avg_cr"]], how="left")
    df["LAF_out_pct"] = df["LAF_out_avg_cr"] / res_l * 100
    df["DeficitOut"] = np.where(df["LAF_out_avg_cr"].notna(), (df["LAF_out_avg_cr"] > 0).astype(float), np.nan)
    log("Outstanding LAF merged: months with data", int(df["LAF_out_avg_cr"].notna().sum()), True)
else:
    log("Outstanding LAF file", "not yet collected (LAF_outstanding_monthly.csv)", False)

# robustness versions (never used in main tables)
lo_q, hi_q = cfg["winsor"]
for c in ["LAF_auc", "LAF_std", "OMO", "FwdInt"]:
    df[f"{c}_slog"] = slog(df[c])
    df[f"{c}_wins"] = winsorise(df[c], lo_q, hi_q)
df["FwdInt_usd"] = df["FwdPos_usd_mn"]                          # raw US$ mn, same sign as FwdInt (+ = net sales)
df["FwdInt_z"] = (df["FwdInt"] - est["FwdInt"].mean()) / est["FwdInt"].std()

# ----------------------------------------------------------------------------- checks
sm = df[df.in_sample == 1]
log("Estimation sample months (expect 132)", len(sm), len(sm) == 132)
log("FwdInt source", FWD_SOURCE, ("flows" in FWD_SOURCE))
_n = int(sm["FwdInt"].notna().sum()); log("FwdInt: sample months filled (need 132)", f"{_n} of {len(sm)}", _n == len(sm))
if _n:
    log("FwdInt: months where the rupee value was derived from US$ x USD/INR (should be 0)", FWD_FALLBACK_MONTHS, FWD_FALLBACK_MONTHS == 0)
    _agree = (np.sign(sm["FwdPos"]) == np.sign(sm["FwdPos_usd_mn"]))[sm["FwdPos"].notna() & sm["FwdPos_usd_mn"].notna() & (sm["FwdPos_usd_mn"] != 0)]
    log("FwdInt: sign of the Rs-crore net agrees with the sign of the US$ net (months disagreeing)", int((~_agree).sum()), bool(_agree.all()))
    _cc = sm[["FwdInt", "FwdInt_usdscaled"]].dropna().corr().iloc[0, 1]; log("FwdInt: correlation of the Rs-crore and US$ scalings", round(float(_cc), 3), _cc > 0.95)
    log("FwdInt: share of months with net US$ sales (+) / mean / s.d.", f"{(sm['FwdInt'] > 0).mean():.2f} / {sm['FwdInt'].mean():.3f} / {sm['FwdInt'].std():.3f}", True)
log("SwapEvent months (skeleton says 15)", int(sm.SwapEvent.sum()), int(sm.SwapEvent.sum()) == 15)
log("GPR maximum month (expect 2026-03, 326)", f"{sm.GPR_m.idxmax().date()} / {sm.GPR_m.max():.1f}",
    sm.GPR_m.idxmax() == pd.Timestamp("2026-03-01"))
log("Reserves US$ bn: first / last month of sample",
    f"{sm.Reserves_usd_mn.iloc[0] / 1000:.0f} / {sm.Reserves_usd_mn.iloc[-1] / 1000:.0f}", True)
for _c in ["DeficitFull", "DeficitTot"]:
    _y = sm.groupby(sm.index.year)[_c].sum().astype(int).to_dict()
    log(f"{_c} months by year (compare with known deficit episodes before using)", _y, True)
log("Deficit months (Feb 2020 - Mar 2026): count of 1s / months",
    f"{int(sm.Deficit.sum())} / {int(sm.Deficit.notna().sum())}", True)
log("ModSell months", int(sm.ModSell.sum()), True)
core = ["LAF_auc", "LAF_std", "OMO", "FwdInt", "FII", "lnVIX", "lnBV", "lnGVIX", "lnGPR",
        "dINR", "dRepo", "dG10Y", "lnVIX_l1", "lnBV_l1"]
complete = sm[core].dropna()
log("Complete-case months for Steps 3-5 (core variables + lags)", len(complete), len(complete) >= 125)
for c in core:
    n = int(sm[c].isna().sum())
    if n:
        first = sm.index[sm[c].isna()][0].strftime("%Y-%m")
        log(f"Missing in sample: {c}", f"{n} (first {first})", False)

# ----------------------------------------------------------------------------- codebook
CODEBOOK = [
    ("LAF_auc", "RBI's LAF decision: monthly sum of WSS T8 (VRR - VRRR + LTRO + TLTRO + special facilities - MSS [- special reverse repo] + fixed-rate window after 2022-04-08) / Reserves(t-1) x 100", "% of reserves"),
    ("LAF_std", "Bank-initiated residual: (MSF + SLF - SDF + fixed-rate window before 2022-04-08), per calendar day, / Reserves(t-1) x 100", "% of reserves"),
    ("OMO", "OMO_net_m / Reserves(t-1) x 100", "% of reserves"),
    ("FwdInt", "RBI net US$ SALES minus PURCHASES in the month (RBI Bulletin, OTC segment; Rs crore = minus the Bulletin's Rs-billion net x 100) / Reserves(t-1) in Rs crore x 100; + = net sales (rupee absorbed), - = net purchases (rupee injected). Flows, not the outstanding forward position.", "% of reserves"),
    ("FwdDev / ModSell", "FwdInt minus its trailing 36-month rolling median (min 12 obs, assumption); ModSell = 1 if FwdDev > +0.5 (unusually heavy net US$ sales)", "pp; dummy"),
    ("Deficit", "1 if LAF_auc > 0; defined only from Feb 2020 (blank before) - the skeleton definition", "dummy"),
    ("DeficitFull", "1 if LAF_auc > 0, every month of the sample (sensitivity; pre-2020 auction sums are contaminated by overnight VRRR fine-tuning)", "dummy"),
    ("DeficitTot", "1 if total LAF per calendar day (auctions + standing facilities) > 0; Rev Repo before 8 Apr 2022 and SDF after are both absorption (sensitivity)", "dummy"),
    ("SwapEvent", "1 if FXSwap_net_m != 0", "dummy"),
    ("FII", "(FII_Eq + FII_Debt) / Reserves(t-1) x 100, lagged one month", "% of reserves"),
    ("lnVIX, lnBV, lnGVIX, lnGPR", "Natural logs of India VIX avg, BondVol, Global VIX avg, GPR", "log"),
    ("dINR", "100 x d ln USD/INR (monthly average)", "%"),
    ("dRepo, dG10Y", "First differences of repo rate and 10Y yield (monthly avg)", "pp"),
    ("HighGVIX, HighGPR", "1 if above 75th percentile of the estimation sample (_p90 versions for robustness)", "dummy"),
    ("COVID / PostSDF / WAR", "2020-03..2020-12 / from 2022-04 / 2022-02..2022-06", "dummy"),
    ("Flag_Mar2026, in_sample", "Influence flag; 1 for Apr 2015 - Mar 2026", "flag"),
    ("*_l1", "One-month lag", "-"),
    ("*_slog, *_wins, FwdInt_usd (= net US$ mn), FwdInt_z, FwdInt_usdscaled", "Robustness / cross-check versions only", "-"),
    ("LAF_out_avg_cr, LAF_out_pct, DeficitOut", "Outstanding net LAF position (only if LAF_outstanding_monthly.csv supplied)", "Rs cr; %; dummy"),
]

# ----------------------------------------------------------------------------- write
final = df.reset_index().rename(columns={"index": "Date"})
final["Date"] = final["Date"].dt.strftime("%Y-%m")
final.to_csv(os.path.join(cfg["out_dir"], "final_dataset.csv"), index=False)
with pd.ExcelWriter(os.path.join(cfg["out_dir"], "final_dataset.xlsx"), engine="openpyxl") as xw:
    final.to_excel(xw, sheet_name="Final", index=False)
    pd.DataFrame(CODEBOOK, columns=["Variable", "Construction", "Unit"]).to_excel(xw, sheet_name="Codebook", index=False)
    pd.DataFrame(checks, columns=["Check", "Result", "Status"]).to_excel(xw, sheet_name="Checks", index=False)
    wm.reset_index().rename(columns={"index": "Date"}).to_excel(xw, sheet_name="WSS_monthly", index=False)

if __name__ == "__main__":
    pd.set_option("display.width", 200, "display.max_colwidth", 90)
    print(pd.DataFrame(checks, columns=["Check", "Result", "Status"]).to_string(index=False))
    print(sm[["LAF_auc", "LAF_std", "OMO", "FwdInt", "FII", "dINR"]].describe().round(3).to_string())
