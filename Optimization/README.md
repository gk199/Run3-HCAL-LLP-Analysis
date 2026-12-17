# SR Optimization

## v8: `optimize_cuts_v8.py`

This script is for the v8 DNNs, with the v8.1 minituples scored in `v8.1/Scores_v8/`. `optimize_cuts.py` (described below) is kept unchanged so the v5.6/v7 results can still be reproduced. Compared with it:

- **Split by year (2022 / 2023), not by BPix.** The v8 networks are trained per year, so 2023C data and the 2023preBPix signal belong to 2023. File lists and years come from `Classifiers/Training_v8/samples_v8.py`.
- **One working point per (year, category), shared by all 10 central MH125 signal points** (MS 15/23/30/40/55 × cτ 3000/10000 mm).
  - Each point is measured against its own best cut: R = the fraction of its best significance that a WP keeps.
  - In each cell, the chosen WP maximises the worst R over the points (minimax), so no mass point is sacrificed.
  - The summary then gives each point's expected-exclusion loss with all four shared WPs applied together.
- **Blinded by construction.** Data fills only two 1D histograms:
  - the depth score in the CR (inclusive < 0.2);
  - the inclusive score below a depth floor (default 0.5, set with `--depth-floor`).

  The background is the ABCD prediction `N(incl >= x, depth < floor) × N(CR, depth >= y) / N(CR, depth < floor)`, and tripwires raise if anything else is booked.
- **Minimum inclusive cut, `--min-incl` (default 0.5):** keeps a VR (0.2 ≤ inclusive < cut) and inclusive sidebands for the closure test. Without it, 2022 chooses an inclusive cut of 0.2: with depth ≥ 0.99 the 2022 inclusive DNN adds nothing, and `optimize_cuts_v8_unmodified.py` agrees. The summary gives what the constraint costs each point; `--min-incl 0.2` turns it off.
- **Significance:** Asimov exclusion Z, including the statistical uncertainty of the background prediction.
- **Cut values are bin edges, applied as `score >= cut`** (as in `FakeRate/`). The bins are 0.005 wide.

```
python3 optimize_cuts_v8.py --data -s v8                 # blinded data histograms -> data_hists_v8_v8.root (a few minutes)
python3 optimize_cuts_v8.py --signal --optimize -s v8    # signal maps -> signal_v8_<point>_v8.npz, then the WPs
python3 optimize_cuts_v8.py --optimize -s v8             # re-run only the choice, e.g. after changing settings at the top
```

**Outputs:**
- `SR_optimization_summary_v8_<tag>.txt`: the WPs, a per-point table (μ*, μ at the shared WPs, the loss, R, S, each point's own best WP), and rows ready to paste into `FakeRate/my_scan.txt`.
- `Plots/v8_minR_<cat>_<year>_<tag>.png`: the worst-case R map with each point's R = 0.95 contour.
- `Plots/v8_bkgpred_<cat>_<year>_<tag>.png`: the predicted background.

**Quick test:** `--eras 2022Dv1 --points HToSSTo4B_MH125_MS15_CTau3000 -s test`.

## About

This simple SR optimization script runs computes the optimal SR cuts on the inclusive and depth score on a specific signal point. Here, a "shallow" background estimation method is used, which is basically an ABCD method -- similar to the full background estimation but inclusive in jet pt and eta. This uses a "brute force" approach, where the significance is calculated for a grid of score cuts. 

## Run 

See options:
```
python3 optimize_cuts.py -h

# Usage: 
python3 optimize_cuts.py -i <input-filetag> -s <settings-filetag> <optional arguments: -c, -p, -t>
```
To calculate significance for a grid of signal points with `-c`. The output will be a .npy file. This step may take a while, so it has been decoupled from the plotting step (next step). Note that the `deleteme_skimtemp_*.root` files can be deleted after this step is completed.
```
python3 optimize_cuts.py -i HToSSTo4B_125_50_CTau3000 -s mytest -c
```
Now updated to split into pre and post-BPix:
```
python3 optimize_cuts.py --sig22 HToSSTo4B_MH125_MS50_CTau3000_22.txt --sig23 HToSSTo4B_125_50_CTau3000 -s test -c -p
./run_examples.sh

python3 optimize_cuts_v8_unmodified.py \
    --sig22 SignalLists_v8/HToSSTo4B_MH125_MS15_CTau3000_2022.txt \
    --sig23 SignalLists_v8/HToSSTo4B_MH125_MS15_CTau3000_2023.txt -s v8unmod -c -p
```
To plot the map/grid of significance values and their contours, use the option `-p`. This will read in information from .npy files, so the input signal tag and settings tags will both need to match what you used with the calculation step.
```
mkdir Plots
python3 optimize_cuts.py -i HToSSTo4B_125_50_CTau3000 -s mytest -p
```
To print out misc information to the termial, use option `-t`. This is really just for playing around and isn't really part of this tool. Feel free to edit for your own usage.
```
python3 optimize_cuts.py -i HToSSTo4B_125_50_CTau3000 -s mytest -t
```
To run everything:
```
# You will need to make a "Plots" directory
python3 optimize_cuts.py -i HToSSTo4B_125_50_CTau3000 -s mytest -c -p -t
```
To run over all (private) signal points:
```
source run_examples.sh
```

## Editing Additional Options

You can edit additional options directly in `optimize_cuts.py`. Many of these are towards the top of the script, under `Modify Me`:

The following parameters *only* control inputs to the `calculate_results` (`-c`) function. The plot_results (`-p`) function automatically stores these variables in the .npy file:
* `root_file_path`
* `version`
* `n_bins_global`
* `score_range_incl_global`
* `score_range_depth_global`
* `score_mode` -- use combination inclusive+depth ("Normal"), or only inclusive ("InclusiveOnly"), or only depth ("DepthOnly") to define analysis regions

The following parameters *only* control inputs to the `plot_results` (`-p`) function:
* `combine_years` -- if True, requires optimal scores be the same in 2022 and 2023; if False, permits different optimal scores in different years
