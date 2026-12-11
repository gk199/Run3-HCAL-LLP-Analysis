"""Shared configuration for the v8 DNN retraining (runner-v8.py, runner-v8-depth.py, AddScores_v8Inclusive.sh).

Year split (2022 / 2023) instead of the BPix split. The minituple era_category cannot be used for this, because
category 2 merges 2022postEE / 2022EFG with 2023preBPix / 2023C (DisplacedHcalJetAnalyzer/src/EventHelper.cxx).
Every v8.1 MC file holds a single campaign (named in the file) and data files are per era, so the year is assigned
per file and cross-checked against era_category and the run number of the first chunk (check_year)."""
import os
import numpy as np

V81 = "/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v8.1/"
SCORES_V8_DIR = V81 + "Scores_v8Inclusive/"             # data re-scored with the v8 inclusive DNNs (AddScores_v8Inclusive.sh)
H5_DIR = "/eos/user/g/gkopp/LLP_Analysis/h5_v8/"         # h5 caches (AFS work is nearly full); never the v7 cache folder
NORM_CONSTANTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../Archive/norm_constants_v7.csv")  # same as v7 (= v4)

# ---- Signal: central MH125, all four campaigns. Add the heavy-mass v8.1 files here when they are combined.
CAMPAIGNS = ["2022preEE", "2022postEE", "2023preBPix", "2023postBPix"]
SIGNAL = [f"minituple_HToSSTo4B_MH125_MS{ms}_CTau{ct}_Premix_{c}.root"
          for ms in (15, 23, 30, 40, 55) for ct in (3000, 10000) for c in CAMPAIGNS]
# SIGNAL += [f"minituple_HToSSTo4B_MH250_MS120_CTau10000_Premix_{c}.root" for c in CAMPAIGNS]   # example: heavy mass, when available
# SIGNAL += ["minituple_HToSSTo4B_125_50_CTau3000.root"]                                        # private samples have no era in the name: postBPix

# ---- Data. Inclusive training reads PerJet_NoSel from the unscored files; depth training reads NoSel with v8 inclusive scores.
DATA_ERAS = ["2022Cv1", "2022Dv1", "2022Ev1", "2022Fv1", "2022Gv1",
             "2023Cv1", "2023Cv2", "2023Cv3", "2023Cv4", "2023Dv1", "2023Dv2"]
DATA_UNSCORED = [f"minituple_data_{e}.root" for e in DATA_ERAS]
DATA_SCORED_V8 = ["Scores_v8Inclusive/" + f.replace(".root", "_scores.root") for f in DATA_UNSCORED]

PRIVATE_POSTBPIX = {"minituple_HToSSTo4B_125_50_CTau3000.root", "minituple_HToSSTo4B_250_120_CTau10000.root",
                    "minituple_HToSSTo4B_350_160_CTau10000.root", "minituple_HToSSTo4B_350_80_CTau500.root"}
RUN_2022_2023_BOUNDARY = 365000   # 2022 data runs end at ~362760, 2023 data runs start at ~366400; MC has run == 1


def campaign_of(fname):
    """(year, expected era_category, is_data) for a minituple file name. Raises on anything unrecognised."""
    b = os.path.basename(fname)
    for c, cat in (("2022preEE", 1), ("2022postEE", 2), ("2023preBPix", 2), ("2023postBPix", 3)):
        if c in b:
            return int(c[:4]), cat, False
    if b in PRIVATE_POSTBPIX:
        return 2023, 3, False
    if "minituple_data_" in b:
        era = b.split("minituple_data_")[1][:5]          # e.g. 2022E, 2023C
        cat = {"2022C": 1, "2022D": 1, "2022E": 2, "2022F": 2, "2022G": 2, "2023C": 2, "2023D": 3}.get(era)
        if cat is not None:
            return int(era[:4]), cat, True
    raise ValueError(f"Cannot assign a year to {b}: add it to samples_v8.campaign_of")


def year_of(fname):
    return campaign_of(fname)[0]


def check_year(fname, era_category, run):
    """Cross-check the file-name year against era_category and run of a chunk. Raises on any mismatch."""
    year, cat, is_data = campaign_of(fname)
    cats = np.unique(np.asarray(era_category))
    if len(cats) and not (len(cats) == 1 and cats[0] == cat):
        raise RuntimeError(f"{os.path.basename(fname)}: era_category {cats} in file, expected {cat} from the file name")
    run = np.asarray(run)
    if len(run):
        if is_data:
            ok = (run < RUN_2022_2023_BOUNDARY).all() if year == 2022 else (run >= RUN_2022_2023_BOUNDARY).all()
            if not ok:
                raise RuntimeError(f"{os.path.basename(fname)}: runs {run.min()}-{run.max()} inconsistent with year {year}")
        elif not (run == 1).all():
            raise RuntimeError(f"{os.path.basename(fname)}: MC file with run != 1")
    return year


def require_files(files, tree):
    """Stop with a list of every missing file / missing tree before any long processing starts."""
    import uproot
    problems = []
    for f in files:
        p = V81 + f
        if not os.path.exists(p):
            problems.append(f"missing file: {p}")
            continue
        try:
            with uproot.open(p) as F:
                if tree not in F:
                    problems.append(f"no '{tree}' tree in: {p}")
        except Exception as e:   # e.g. hadd output whose header was never finalised (ROOT recovers it, uproot cannot)
            problems.append(f"unreadable by uproot ({type(e).__name__}): {p}")
    if problems:
        raise SystemExit("Input check failed:\n  " + "\n  ".join(problems))
