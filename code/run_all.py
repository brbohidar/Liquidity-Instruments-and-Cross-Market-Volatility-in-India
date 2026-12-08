"""
run_all.py - rebuilds the dataset and every result, from the raw files, in one go.

    python code/run_all.py            # full run (about 15-30 minutes: the bootstraps are long)
    python code/run_all.py --quick    # 2-3 minute dry run with small bootstraps (numbers not final)

Steps:
  01  data/raw/*            -> data/processed/final_dataset.xlsx   (build_final_dataset.py)
  02-12  each notebook      -> outputs/<step>/ (tables.xlsx and figures); the notebooks are saved with their outputs
  13  summary               -> outputs/results_workbook.xlsx       (all tables in one workbook)
"""
import os, sys, glob, subprocess, time
import nbformat
from nbclient import NotebookClient

HERE = os.path.dirname(os.path.abspath(__file__))
if "--quick" in sys.argv:
    os.environ["DISS_QUICK"] = "1"

RAW = os.path.join(HERE, "..", "data", "raw")
NEEDED = ["Dataset_new.xlsx", "WSS_Table_No__08___Liquidity_Operations_by_RBI.xlsx",
          "RBIB_Table_No._04___Sale_Purchase_of_U.S._Dollar_by_the_RBI.xlsx"]
missing = [f for f in NEEDED if not os.path.exists(os.path.join(RAW, f))]
if missing:
    sys.exit("The raw data are not distributed with this repository. Download them as described in data/README.md "
             "and save them in data/raw/ as:\n  " + "\n  ".join(missing))

t0 = time.time()
print("[01] building the final dataset ...", flush=True)
subprocess.run([sys.executable, os.path.join(HERE, "01_data_construction", "build_final_dataset.py")], check=True)
states = os.path.join(HERE, "..", "data", "processed", "derived_states.csv")
if os.path.exists(states):
    os.remove(states)              # rebuilt by steps 04 and 05

for nb_path in sorted(glob.glob(os.path.join(HERE, "[0-9][0-9]_*", "*.ipynb"))):
    name = os.path.basename(nb_path)
    print(f"[{name[:2]}] running {name} ...", flush=True)
    t = time.time()
    nb = nbformat.read(nb_path, as_version=4)
    NotebookClient(nb, timeout=None, kernel_name="python3",
                   resources={"metadata": {"path": os.path.dirname(nb_path)}}).execute()
    nbformat.write(nb, nb_path)
    print(f"     done in {time.time() - t:,.0f} s", flush=True)

print(f"All steps finished in {(time.time() - t0) / 60:,.1f} minutes. Combined workbook: outputs/results_workbook.xlsx")
