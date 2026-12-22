# Cut-flow Table

The first argument is the ROOT file to evaluate the cutflow on, and the second is the jet pT cut (typically 40 or 60 GeV) -- only an option in the background estimation cutflow file as of now.
```
python3 CutflowTable.py /eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v3.0/minituple_v3.0_LLP_MC_ggH_HToSSTobbbb_MH-350_MS-80_CTau500_13p6TeV_2023_11_29.root

python3 BkgEstimation.py /eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v3.6.1/minituple_v3.6_LLPskim_Run2023_HADD.root 60
```
With option to print as table to terminal, or print in a latex format (`print_latex = True`).

# Final Analysis Selections (LLP MC)
```
python3 FinalAnalysisCutflow.py --inc 0.97 --depth 0.95 --latex
python3 FinalAnalysisCutflow.py --inc 0.97 --depth 0.95 --truth --latex

python3 FinalAnalysisCutflow.py file.root --depth 0.965 --depth-sjdc 0.975 --inc 0.845 --inc-sjdc 0.375

python3 FinalAnalysisCutflow.py --file <your_file.root> --latex --depth 0.965 --depth-sjdc 0.975 --inc 0.845 --inc-sjdc 0.375
python3 FinalAnalysisCutflow.py --file <your_file.root> --latex --truth --depth 0.965 --depth-sjdc 0.975 --inc 0.845 --inc-sjdc 0.375

--no-l1-prescale
--no-hlt-prescale
--truth

python3 ScanDNNCuts.py --inc  0.90 0.95 0.97 0.99 --depth 0.90 0.93 0.95 0.97
```

There is also a bash script to do the cutflows, which outputs them in tex to a `cutflow` directory:
```
./run_cutflows.sh -l                        # list known mass points
./run_cutflows.sh -n MH350_MS80_CTau500     # print commands, run nothing
./run_cutflows.sh MH125_MS50_CTau3000
./run_cutflows.sh MH125_MS50_CTau3000 MH250_MS120_CTau10000 MH350_MS160_CTau10000 MH350_MS80_CTau500
```
Changing the L1 and HLT prescales must be done in the bash script (line 93) as well as the truth information.

## All central MH125, 3 m samples at once (v8.1)
```
python3 MultiEraCutflow.py
```
Reads the 5 LLP masses in all 4 eras, and writes the tables to `cutflows_v8_MH125_CTau3000/`:
* `cutflow_byEra.tex`: one table per mass, split by era
* `cutflow_Run3.tex`, `cutflow_Run3_truth.tex`: sum over eras for all masses, with L1 and HLT prescales / L1 only / neither, without and with LLP truth matching
* `cutflow_appendix_L1.tex`: events firing `L1_DoubleLLPJet40`, and events passing the L1 without it

Yields include `lumi_frac`, so eras add up to Run 3. The v8 DNN cuts (one set per year) are set at the top of the script. `run_cutflows.sh` still uses the v7 files and the v5.6 cuts, so do not use it for v8.1.

# Lifetime Reweighting Check
```
python3 LifetimeReweight.py --v56-closure --latex
```

Note that efficiencies reported in these scripts are fractions of produced events, and will be lower than the cutflow table ' "% of All", as that counted stored events (after some selections).
