# Data: sources and how to rebuild the input files

The raw data are **not included** in this repository. The series come from RBI, NSE, FRED, NSDL, CCIL/FBIL and the Geopolitical Risk index, and the author does not have permission to redistribute them. This file lists where each series was collected from, so you can download them yourself and reproduce every result.

The links below point to the pages the series were collected from, or to the publisher's official download page where the exact page could not be confirmed. Site layouts change; if a link moves, search the publisher's site for the table name given.

## What `code/run_all.py` expects

Put these files in `data/raw/` with exactly these names:

| File | Required | What it is |
|---|---|---|
| `Dataset_new.xlsx` (sheet `Dataset1`) | yes | The monthly series listed in Table A below, one row per month, `Date` in the first column |
| `WSS_Table_No__08___Liquidity_Operations_by_RBI.xlsx` | yes | RBI WSS Table 8, daily, downloaded from DBIE (Table B) |
| `RBIB_Table_No._04___Sale_Purchase_of_U.S._Dollar_by_the_RBI.xlsx` | yes | RBI Bulletin Table 4, monthly, downloaded from DBIE (Table B) |
| `manual_inputs.csv` | included | Three pre-sample values (February/March 2015) needed for the first lags; already in this folder |

Sample: **April 2015 to March 2026** (132 months). Also download **February and March 2015**, which are used only for lags and for scaling April 2015 by the previous month's reserves.

Then run `python code/run_all.py`. Step 01 builds `data/processed/final_dataset.xlsx`, and the build checks in its `Checks` sheet flag any file that does not match the expected layout.

## Table A: monthly series in `Dataset_new.xlsx`

| Column | Variable | Unit | Source | Link |
|---|---|---|---|---|
| `IndiaVIX_avg_m` | India VIX, monthly average of daily closes | index | NSE, *Historical Data: India VIX* | https://www.nseindia.com/reports-indices-historical-vix |
| `GlobalVix_avg_m` | CBOE Volatility Index (VIX), monthly average of daily closes | index | FRED, series `VIXCLS` | https://fred.stlouisfed.org/series/VIXCLS |
| `GPR_m` | Geopolitical Risk index (Caldara and Iacoviello, 2022), monthly average of the daily "Recent GPR" index | index | GPR index website (daily data file) | https://www.matteoiacoviello.com/gpr.htm |
| `BondVol_m` | 10-year G-sec yield volatility: average monthly standard deviation of the 10Y benchmark G-sec, as published by CCIL | % points | CCIL, *Rakshitra* (monthly magazine), statistics section on the government securities market | CCIL website → Publications → Rakshitra: https://www.ccilindia.com (archive of past issues: https://old.ccilindia.com/Documents/Rakshitra/) |
| `BondYield_avg_m` | 10-year G-sec yield, monthly average | % | CCIL, *Tenor-wise Indicative Yields* (10Y), https://www.ccilindia.com/tenorwise-indicative-yields; also RBI DBIE, *Month-end Yield of SGL Transactions in Government Dated Securities* | https://data.rbi.org.in |
| `USDINR_avg`, `USDINR_end` | USD/INR reference rate, monthly average and month-end | Rs per US$ | RBI reference rate (to July 2018), FBIL reference rate (from July 2018); both on RBI DBIE | https://www.rbi.org.in/scripts/ReferenceRateArchive.aspx, https://www.fbil.org.in, https://data.rbi.org.in |
| `Reserves_cr` | Foreign exchange reserves, end of month | Rs crore | RBI, WSS Table 2 *Foreign Exchange Reserves* (long series on DBIE) | https://data.rbi.org.in |
| `OMO_net_m` | Net open market operations (purchases − sales) | Rs crore | RBI DBIE, *Monthly Open Market Operations of the Reserve Bank of India* | https://data.rbi.org.in |
| `Repo_rate_m` | Policy repo rate, end of month | % | RBI DBIE, policy rates | https://data.rbi.org.in |
| `FII_Eq_cr`, `FII_Debt_cr` | Net FPI investment in equity and debt | Rs crore | NSDL FPI Monitor, *FPI Net Investment Details (Calendar Year)*, monthly | https://www.fpi.nsdl.co.in/web/Reports/Yearwise.aspx?RptType=6 |
| `LAF_net_m` | Net LAF injection | Rs crore | RBI DBIE, *Repo/Reverse Repo Auctions under LAF* (kept for reference; the models use the WSS Table 8 split instead) | https://data.rbi.org.in |
| `FXSwap_net_m` | Net USD/INR swap auctions | Rs crore | RBI press releases on FX swap auctions (used only for the SwapEvent dummy in the robustness checks) | https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx |
| `FwdPos_usd_mn`, `FwdPos_cr` | Net forward position | US$ mn; Rs crore | Not needed: step 01 rebuilds these from RBI Bulletin Table 4 (Table B) | — |

## Table B: RBI tables read directly by the build script

| File | Source | What the code uses | Link |
|---|---|---|---|
| WSS Table 8 | RBI, *Weekly Statistical Supplement*, Table 8 *Liquidity Operations by RBI*. Long daily series on DBIE. | Repo, reverse repo, VRR, VRRR, MSF, SDF, SLF, MSS, LTRO, TLTRO, special facilities, OMO, net injection (Rs crore), aggregated to months and split into `LAF_auc` and `LAF_std` | https://data.rbi.org.in (DBIE) · WSS publication page: https://www.rbi.org.in (Publications → Weekly → Weekly Statistical Supplement) |
| RBI Bulletin Table 4 | RBI DBIE, *Sale/Purchase of U.S. Dollar by the RBI* (OTC segment) | Monthly purchases and sales (US$ mn) and the rupee value of the net (Rs crore); gives `FwdPos` (sales +) and `FwdInt` | https://data.rbi.org.in (DBIE) |

## Pre-sample values (`manual_inputs.csv`)

| Date | Variable | Value | Use |
|---|---|---|---|
| Feb 2015 | `Reserves_cr` | 2,088,260 | scales March 2015 flows (needed for the April 2015 lags) |
| Feb 2015 | `USDINR_avg` | 62.0376 | gives `dINR` for March 2015 |
| Mar 2015 | `OMO_net_m` | −710 | gives the OMO lag for April 2015 |

These come from the same sources as the matching columns in Table A.

## Terms of use

Each publisher's terms apply to the data you download. CCIL, for example, notes that it does not authorise commercial use of its website data without written permission. When citing the GPR index, its authors ask that you name the website and the date of download.
