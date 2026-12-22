# v8 DNN retraining (inclusive + depth, split by year, v8.1 minituples)

## What changed with respect to v7 (`Archive/runner-v7.py`, `Archive/runner-v7-depth.py`)
- **One network per year** (2022, 2023) instead of era categories 1+2 / 3.
- **Inclusive DNN signal:** only jets matched to a generator-level LLP or its decay products (`perJet_isTruthMatched == 1`, applied in `classify_sig_inclusive`).
- **Depth DNN:** unchanged selection.
  - Signal: LLP-matched depth candidates.
  - Background: depth candidates in the data CR, where the other jet's inclusive score is < 0.2. That score now comes from the v8 inclusive DNN.
- **Inputs:** v8.1 minituples, with file lists in `samples_v8.py`. The signal is central MH125; add heavy-mass files to `SIGNAL` when they are available.
- **h5 caches:** in `/eos/user/g/gkopp/LLP_Analysis/h5_v8/`, never the v7 folders.
- **Models:** `inclusive_model_v8_<year>.keras` and `depth_model_v8_<year>.keras`, written to this folder.
- **Unchanged from v7:** network, features, normalisation constants (`Archive/norm_constants_v7.csv` = `Evaluate/norm_constants_v4.csv`), learning rate, batch size, the 80/20 train/test split on the 1000th digit of pT, and `select_safety`.

### Why the minituples do not need to be re-run
`era_category` puts 2022postEE / 2022EFG and 2023preBPix / 2023C together in category 2, so it cannot split by year. Instead, each file has one year, which `samples_v8.campaign_of` takes from the file name:
- MC: campaign in the name.
- Data: era in the name.

`check_year` then cross-checks every chunk against `era_category` and the run number:
- Data runs below 365000 are 2022; runs above are 2023.
- MC has run == 1.

## Prerequisites
- **Virtual environment:** `source ../VirtualEnvs/keras2pt13pt1/bin/activate`
- **Unscored v8.1 data files `minituple_data_<era>.root`, with the `PerJet_NoSel` tree, for:**
  - 2022 Cv1, Dv1, Ev1, Fv1, Gv1.
  - 2023 Cv1–Cv4, Dv1, Dv2.
- **Signal:** the 40 MH125 v8.1 files listed in `samples_v8.SIGNAL`.
- **Disk space:** the re-scored data in `v8.1/Scores_v8Inclusive/` needs about 100 GB in the group area.

## Run order
Run everything in tmux: a logout kills interactive jobs.
```
cd Classifiers/Training_v8
python3 runner-v8.py --check                 # every file read, year cross-checked, candidate counts; no training
python3 runner-v8.py --year both             # reads the minituples once, trains 2022 then 2023

cd ..                                        # Classifiers/
./Training_v8/AddScores_v8Inclusive.sh       # data + v8 inclusive scores -> v8.1/Scores_v8Inclusive/

cd Training_v8
python3 runner-v8-depth.py --check           # must print no MISSING lines
python3 runner-v8-depth.py --year both
```

## Options (both runners)
- `--year 2022|2023|both`
- `--no-load`: reuse the h5 caches instead of re-reading the minituples. For example, use it to retrain with another seed.
- `--seed N`: the default is 311, as in v7. A different seed adds `_sN` to the model names.
- `--mode train|eval|constants`
- `--check`: reads the first 100k entries of every file and trains nothing. It prints:
  - the year,
  - the `era_category` and run check,
  - how many jets the training selection keeps.

  A file that is missing or unreadable is printed as `MISSING`. The training itself stops up front on any such file.

## Outputs
- **Models:** `*_model_v8_<year>.keras`, plus `*_checkpoint.keras`.
- **Plots:** `ModelLoss_*.png`, `ROC1v1_*.png`, `ROC1vA_*.png`.
- **Mutual information:** `mutual_info_*.csv`.
- **h5 caches in `/eos/user/g/gkopp/LLP_Analysis/h5_v8/`:**
  - Inclusive: `inclusive_signal_v8.h5` and `inclusive_background_v8.h5`.
  - Depth: one cache per file (`signal_*.h5`, `background_*.h5`), plus `combined_selected_y<year>.h5`.

## Scoring script output option
`Evaluate/ScoresToEventBased_iterate.py -o <dir>` writes `<dir>/<input stem>_scores.root` and drops any score branches already in the input. Without `-o` it writes `<input>_scores.root` next to the input, as before. This is used by `AddScores.sh` and condor.

## Known pitfall: hadd output that uproot cannot read
If uproot raises `DeserializationError` on a file that ROOT opens fine, the hadd header was never finalised. Check the first bytes of the file: the fEND value does not match the file size. This happened to 2022Fv1 on 2026-12-09. To fix it:
```
hadd -f minituple_data_<era>_fixed.root minituple_data_<era>.root
mv minituple_data_<era>_fixed.root minituple_data_<era>.root
```
Before replacing the original, compare the entry counts.

## Blinding
- The inclusive training uses W+jets data jets only.
- The depth training reads data only from the CR (other jet's inclusive score < 0.2).
- Scoring data with the inclusive DNN alone is the first DNN cut, which is allowed.
- Nothing here reads or prints a data yield with both DNN cuts applied.

## After training
1. Derive working points for each year.
2. Re-score signal and data with both v8 models (see below).
3. Check VR closure with the sideband TF method (`FakeRate/SidebandParameterization_BkgPred.py`).
4. Compute limits.

## Scoring with both v8 taggers (after both trainings are done)
This adds the v8 depth and inclusive scores to every signal and data file. The year of each file decides which pair of models is used:
- 2022preEE, 2022postEE and 2022 data use the `_2022` models.
- 2023preBPix, 2023postBPix and 2023 data use the `_2023` models.

The output goes to a new folder, `v8.1/Scores_v8/`, through `-o`. Neither the production `minituple_*_scores.root` files nor the depth-training inputs in `Scores_v8Inclusive/` are overwritten.

The file list and years come from `samples_v8.py`, so the files scored are exactly the ones used in the training. Run it from `Classifiers/`, in tmux, with the venv active:
```
cd Classifiers
V81=/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v8.1
OUT=$V81/Scores_v8/
ls Training_v8/depth_model_v8_{2022,2023}.keras Training_v8/inclusive_model_v8_{2022,2023}.keras || echo "MISSING MODEL: stop here"

python3 -c "import sys; sys.path.insert(0, 'Training_v8'); import samples_v8 as S; [print(f, S.year_of(f)) for f in S.SIGNAL + S.DATA_UNSCORED]" |
while read f year; do
    echo "$f -> year $year"
    python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/$f -t NoSel \
        -d Training_v8/depth_model_v8_${year}.keras -i Training_v8/inclusive_model_v8_${year}.keras \
        -c Evaluate/norm_constants_v4.csv -m filewrite -o $OUT < /dev/null
done
```
- **To score only part of the list,** use `S.SIGNAL` or `S.DATA_UNSCORED` alone in the `python3 -c` line. For example, run signal and data in two tmux windows.
- **Other samples,** such as heavy-mass signal or W+jets MC for closure tests: add them to `samples_v8.py`, which also teaches `year_of` how to read their names. Alternatively, run the same command by hand with the models for their year.
- **Run time:** about 3–4 minutes per million events per pass, measured with the inclusive model alone on 2022Dv1. With the depth model as well, expect somewhat more. All of the data (~70M+ events) takes several hours.
- **Output branches:** they keep the v7 names, `jet{i}_scores_depth_LLPanywhere` and `jet{i}_scores_inc_train80`. The analysis scripts read the new files once their input folder points to `Scores_v8/`.
- **Working points first:** the v7 working-point cuts in those scripts are not valid for v8 scores. Replace them with the per-year v8 working points (step 1 above) before running the analysis.
- **Blinding:** the scored data files contain both DNN scores. Scoring itself computes no yields. Any check on these files must follow the blinding rules in the top-level `CLAUDE.md`:
  - Allowed: CR, VR, the SR sideband, and the predicted SR.
  - Never: the data count with both DNN cuts passed.

## Scoring the JES / JER variations of the central MC with the v8 taggers
This is signal MC only: data has no JES or JER variations. The inputs are the merged, unscored files in `v8.1_<var>/`. Do not use the `_scores.root` files there, which have the old v7 scores. The outputs go to `v8.1/Scores_v8_<var>/`:

| `<var>` | Input | Output |
|---|---|---|
| `JES_up` | `MiniTuples/v8.1_JES_up/` | `MiniTuples/v8.1/Scores_v8_JES_up/` |
| `JES_down` | `MiniTuples/v8.1_JES_down/` | `MiniTuples/v8.1/Scores_v8_JES_down/` |
| `JER_up` | `MiniTuples/v8.1_JER_up/` | `MiniTuples/v8.1/Scores_v8_JER_up/` |
| `JER_down` | `MiniTuples/v8.1_JER_down/` | `MiniTuples/v8.1/Scores_v8_JER_down/` |

The models are the same per-year pair as for the nominal `Scores_v8/`, chosen from the file name by `samples_v8.year_of`. The file list is `samples_v8.SIGNAL`, the same 40 MH125 files as the nominal scoring. `-o` creates the output folder.

Run one variation per tmux window. Start with `systemctl --user start tmux.service` (see `Classifiers/README.md`) and stay on the same lxplus node so you can reattach. In each window:
```
cd Classifiers
source VirtualEnvs/keras2pt13pt1/bin/activate
VAR=JES_up                      # window 2: JES_down, window 3: JER_up, window 4: JER_down
MT=/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples
IN=$MT/v8.1_$VAR
OUT=$MT/v8.1/Scores_v8_$VAR/
ls Training_v8/depth_model_v8_{2022,2023}.keras Training_v8/inclusive_model_v8_{2022,2023}.keras || echo "MISSING MODEL: stop here"

python3 -c "import sys; sys.path.insert(0, 'Training_v8'); import samples_v8 as S; [print(f, S.year_of(f)) for f in S.SIGNAL]" |
while read f year; do
    echo "$VAR: $f -> year $year"
    python3 Evaluate/ScoresToEventBased_iterate.py -f $IN/$f -t NoSel \
        -d Training_v8/depth_model_v8_${year}.keras -i Training_v8/inclusive_model_v8_${year}.keras \
        -c Evaluate/norm_constants_v4.csv -m filewrite -o $OUT < /dev/null
done 2>&1 | tee ~/scores_v8_$VAR.log
```
- **Run time:** the nominal signal pass (40 files) took about 4.5 h, so each variation should take about the same. All four can run in parallel, but they may go slower when they share a node.
- **If a window dies:** rerun the loop. Each file is rewritten from scratch, so a partly written output file is replaced. To redo one file, run the single `python3 ...` line with `f=<file>` and `year=<2022|2023>` set by hand.
- **Check when done:** every output must have the same `NoSel` entries as its input and all 8 score branches.
  ```
  python3 - <<'EOF'
  import sys, uproot; sys.path.insert(0, "Training_v8"); import samples_v8 as S
  MT = "/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/"
  for var in ["JES_up", "JES_down", "JER_up", "JER_down"]:
      bad = 0
      for f in S.SIGNAL:
          try:
              n_in = uproot.open(f"{MT}v8.1_{var}/{f}")["NoSel"].num_entries
              t = uproot.open(f"{MT}v8.1/Scores_v8_{var}/{f[:-5]}_scores.root")["NoSel"]
              nsc = len([k for k in t.keys() if "_scores_" in k])
              if t.num_entries != n_in or nsc != 8: bad += 1; print(var, f, n_in, t.num_entries, nsc)
          except Exception as e: bad += 1; print(var, f, "ERROR", repr(e)[:100])
      print(var, "OK" if bad == 0 else f"{bad} BAD", f"({len(S.SIGNAL)} files)")
  EOF
  ```
- **Using them:** point the systematic step of the analysis to `Scores_v8_<var>/` with the per-year v8 working points, the same cuts as nominal `Scores_v8/`.
