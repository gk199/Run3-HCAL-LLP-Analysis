"""
Cutflow tables for the central MH125, ctau = 3 m signal samples (v8.1 minituples),
for all five LLP masses and all four eras at once.

    python3 MultiEraCutflow.py                  # all tables, a few minutes
    python3 MultiEraCutflow.py -o some_dir      # write the .tex files elsewhere

Each of the 20 files is read once and every variant is filled in that pass. Output:

    cutflow_byEra.tex         one table per mass, columns = eras and their sum
                              (L1 and HLT prescales, no truth matching)
    cutflow_Run3.tex          Run 3 sum, columns = masses, one table per weighting:
                              L1 and HLT prescales / L1 prescales only / no prescales
    cutflow_Run3_truth.tex    the same three with LLP truth matching
    cutflow_appendix_L1.tex   events firing L1_DoubleLLPJet40, and events passing the L1
                              without it, each with and without truth matching
                              (L1 and HLT prescales)

NORMALISATION
Every yield is multiplied by lumi_frac, the era's share of the Run 3 luminosity, so the
era columns add up to the Run 3 one. FinalAnalysisCutflow.py applies lumi_frac only in
its extra --lumi-frac row, so its other rows are larger by 1/lumi_frac.

Weights follow FinalAnalysisCutflow.py: the "All" row has no prescale weight, the L1 row
adds L1_prescale_weight, and the rows from the HLT onward add HLT_prescale_weight.
"All" counts the events stored in NoSel, not the produced ones (see LifetimeReweight.py).

Signal MC only: the file names are built from the list below and nothing else is opened.
"""

import os
import sys
import math
import argparse

import ROOT

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from LifetimeReweight import cutflow_steps, SJDC   # noqa: E402


# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────

EOS    = "/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v8.1/Scores_v8"
MASSES = [15, 23, 30, 40, 55]
CTAU   = 3000   # mm

# (era tag in the file name, table header, year of the DNN training and working point)
ERAS = [
    ("2022preEE",    "preEE",    "2022"),
    ("2022postEE",   "postEE",   "2022"),
    ("2023preBPix",  "preBPix",  "2023"),
    ("2023postBPix", "postBPix", "2023"),
]

# v8 working points, from FakeRate/my_scan.txt. One per year: 2023preBPix takes the 2023
# cuts, unlike in v5.6/v7 where it shared the 2022 ones.
WP = {
    "2022": dict(inc_ljdc=0.935, depth_ljdc=0.990, inc_sjdc=0.740, depth_sjdc=0.990),
    "2023": dict(inc_ljdc=0.955, depth_ljdc=0.885, inc_sjdc=0.900, depth_sjdc=0.885),
}

# Same requirement as FinalAnalysisCutflow.py --truth
LLP_TRUTH = (
    "((jet0_MatchedLLP_DecayR >= 177 && jet0_MatchedLLP_DecayR < 295) || "
    " (jet1_MatchedLLP_DecayR >= 177 && jet1_MatchedLLP_DecayR < 295))"
)

# L1 row of the cutflow. "double" and "notdouble" are exclusive and add up to "any".
L1_SEL = {
    "any":       "Pass_L1SingleLLPJet == 1",
    "double":    "L1_DoubleLLPJet40 == 1",
    "notdouble": "L1_DoubleLLPJet40 == 0 && Pass_L1SingleLLPJet == 1",
}
L1_LABEL = {
    "any":       ("Trigger (L1)", "Trigger (L1)"),
    "double":    ("L1 DoubleLLPJet40", r"Trigger (L1 \texttt{DoubleLLPJet40})"),
    "notdouble": ("L1, not DoubleLLPJet40", r"Trigger (L1, not \texttt{DoubleLLPJet40})"),
}

# Weighting -> weight column of the All row, the L1 row, and the rows from the HLT onward
WEIGHTINGS = {
    "L1HLT": ("w_none", "w_l1",   "w_l1hlt"),
    "L1":    ("w_none", "w_l1",   "w_l1"),
    "none":  ("w_none", "w_none", "w_none"),
}
WEIGHT_TEXT = {
    "L1HLT": "with L1 and HLT prescale weights",
    "L1":    "with L1 prescale weights and no HLT prescale weights",
    "none":  "without L1 or HLT prescale weights",
}
CAPTION_WEIGHTS = {
    "L1HLT": "cross-section, luminosity, L1, and HLT prescale weighted",
    "L1":    "cross-section, luminosity, and L1 prescale weighted",
    "none":  "cross-section and luminosity weighted",
}
# Sentence at the end of the caption saying what the table is for
CAPTION_PURPOSE = {
    "L1HLT": "",
    "L1":    " This has no HLT prescale weighting, to evaluate the impact of just the L1 trigger prescales "
             "on the final analysis.",
    "none":  " This has no L1 or HLT trigger prescale weighting, to evaluate the impact of the lower energy "
             "triggers on the final analysis.",
}

# (plain, LaTeX) labels of the rows after the L1 one, in the order of cutflow_steps()
ROW_LABELS = [
    ("Trigger (HLT)",   "Trigger (HLT)"),
    ("Jet pT, eta",     r"$p_T>60$, $|\eta|<1.26$; $p_T>40$, $|\eta|<2.0$"),
    ("LJDC or SJDC",    "LJDC or SJDC"),
    ("dPhi veto",       r"$\Delta\phi$ (beam halo) veto"),
    ("Inclusive DNN",   "Inclusive DNN"),
    ("Depth DNN",       "Depth DNN (final selection)"),
    ("  of which SJDC", r"~~$\hookrightarrow$ of which SJDC"),
]
I_ALL, I_L1, I_HLT, I_FINAL, I_SJDC = 0, 1, 2, 7, 8


# ──────────────────────────────────────────────────────────────────────────────
# Event loop
# ──────────────────────────────────────────────────────────────────────────────

def signal_file(mS, era_tag):
    return f"{EOS}/minituple_HToSSTo4B_MH125_MS{mS}_CTau{CTAU}_Premix_{era_tag}_scores.root"


def process_file(path, year):
    """
    Read one file once. Returns {(truth, l1): {"raw": n, weighting: [(yield, sumw2), ...]}},
    with one (yield, sumw2) per table row. "raw" is the number of MC events in the final
    selection that keep a non-zero weight after both prescales.
    """
    rdf = (ROOT.RDataFrame("NoSel", path)
           .Define("w_none",  "(double)weight * lumi_frac")
           .Define("w_l1",    "w_none * L1_prescale_weight")
           .Define("w_l1hlt", "w_l1 * HLT_prescale_weight"))
    for w in ("w_none", "w_l1", "w_l1hlt"):
        rdf = rdf.Define(f"{w}_sq", f"{w} * {w}")

    later_cuts = [cut for _, cut in cutflow_steps(**WP[year])[1:]]   # everything after the L1
    booked = {}
    for truth in (False, True):
        start = rdf.Filter(LLP_TRUTH) if truth else rdf
        for l1, l1_cut in L1_SEL.items():
            nodes = [start, start.Filter(l1_cut)]
            for cut in later_cuts + [SJDC]:
                nodes.append(nodes[-1].Filter(cut))
            res = {"raw": nodes[I_FINAL].Filter("w_l1hlt > 0").Count()}
            for weighting, (w_all, w_l1, w_rest) in WEIGHTINGS.items():
                cols = [w_all, w_l1] + [w_rest] * (len(nodes) - 2)
                res[weighting] = [(n.Sum(c), n.Sum(f"{c}_sq")) for n, c in zip(nodes, cols)]
            booked[(truth, l1)] = res

    # The actions above are lazy; the first GetValue() runs the event loop for all of them.
    return {
        key: {k: v.GetValue() if k == "raw" else [(s.GetValue(), s2.GetValue()) for s, s2 in v]
              for k, v in res.items()}
        for key, res in booked.items()
    }


def add_columns(columns):
    """Row-by-row sum of several [(yield, sumw2), ...] columns."""
    return [(sum(y for y, _ in row), sum(s2 for _, s2 in row)) for row in zip(*columns)]


# ──────────────────────────────────────────────────────────────────────────────
# Tables
# ──────────────────────────────────────────────────────────────────────────────

def wp_text():
    parts = []
    for year, c in WP.items():
        parts.append(
            f"{year} inclusive $>{c['inc_ljdc']:.3f}$ (LJDC), $>{c['inc_sjdc']:.3f}$ (SJDC), "
            f"depth $>{c['depth_ljdc']:.3f}$ (LJDC), $>{c['depth_sjdc']:.3f}$ (SJDC)"
        )
    return "DNN working point: " + "; ".join(parts) + "."


def percent(num, den, digits):
    return f"{100.0 * num / den:.{digits}f}" if den > 0 else "--"


def make_table(title, caption, label, l1, headers, columns):
    """Print one table as plain text and return it as LaTeX. columns: one [(yield, sumw2), ...] per header."""
    labels = [("All events", "All events"), L1_LABEL[l1]] + ROW_LABELS
    rows = []   # (plain label, LaTeX label, plain cells, LaTeX cells)
    for i, (plain, tex) in enumerate(labels):
        vals = [c[i] for c in columns]
        # The printout keeps 2 decimals and the MC statistical uncertainty; the LaTeX has 1 decimal and none.
        if i >= I_FINAL:
            plain_cells = [f"{y:.2f} +- {math.sqrt(s2):.2f}" for y, s2 in vals]
        else:
            plain_cells = [f"{y:.2f}" for y, _ in vals]
        rows.append((plain, tex, plain_cells, [f"{y:.1f}" for y, _ in vals]))
    # (denominator, row, decimals in the printout, decimals in the LaTeX). "% of all events" would be 0.0 with 1 decimal.
    for name, i_den, digits, tex_digits in (("all events", I_ALL, 4, 4), ("HLT", I_HLT, 2, 1)):
        plain_cells, tex_cells = ([percent(c[I_FINAL][0], c[i_den][0], d) for c in columns]
                                  for d in (digits, tex_digits))
        rows.append((f"Final [% of {name}]", rf"Final selection [\% of {name}]", plain_cells, tex_cells))

    print(f"\n{title}")
    header = f"{'Selection':<24}" + "".join(f"{h[0]:>17}" for h in headers)
    print(header)
    print("-" * len(header))
    for i, (plain, _, cells, _) in enumerate(rows):
        if i == I_SJDC + 1:
            print("-" * len(header))
        print(f"{plain:<24}" + "".join(f"{c:>17}" for c in cells))

    out = [
        r"\begin{table}[htb]",
        r"\centering",
        r"\small",
        rf"\begin{{tabular}}{{l{'r' * len(headers)}}}",
        r"\hline",
        r"\textbf{Selection} & " + " & ".join(rf"\textbf{{{h[1]}}}" for h in headers) + r" \\",
        r"\hline",
    ]
    for i, (_, tex, _, cells) in enumerate(rows):
        if i == I_SJDC + 1:
            out.append(r"\hline")
        out.append(f"{tex} & " + " & ".join(cells) + r" \\")
    out += [r"\hline", r"\end{tabular}", rf"\caption{{{caption}}}", rf"\label{{{label}}}", r"\end{table}", ""]
    return "\n".join(out)


def caption_text(mS_text, totals, weighting, truth, l1="any"):
    l1_note = {
        "any":       "",
        "double":    r", for events firing \texttt{L1\_DoubleLLPJet40}",
        "notdouble": r", for events passing the L1 selection but not firing \texttt{L1\_DoubleLLPJet40}",
    }[l1]
    truth_note = (
        r" At least one of the two leading jets is matched to an LLP with "
        r"$177 \leq R_{\mathrm{decay}} < 295$~cm, in every row including the first."
        if truth else ""
    )
    return (
        rf"Cutflow for $H \to SS \to 4b$, $m_{{H}}=125$~GeV, $m_{{S}}={mS_text}$~GeV, $c\tau={CTAU // 1000}$~m{l1_note}, "
        rf"{CAPTION_WEIGHTS[weighting]}.{truth_note} {totals} (2022 pre and post EE, 2023 pre and postBPix).{CAPTION_PURPOSE[weighting]}"
        "\n% " + wp_text() + "\n"   # LaTeX comment: needs its own line, or it would swallow the closing brace
    )


def write_tex(path, tables):
    with open(path, "w") as f:
        f.write("% Made by CutflowAnalysis/MultiEraCutflow.py\n\n" + "\n".join(tables))


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Cutflow tables for central MH125, ctau = 3 m, all masses and eras.")
    parser.add_argument("-o", "--outdir", default=os.path.join(here, "cutflows_v8_MH125_CTau3000"),
                        help="Directory for the .tex files (default: %(default)s).")
    args = parser.parse_args()

    # Stop before the loop if a file is missing: a Run 3 sum without one era would be wrong.
    missing = [p for m in MASSES for tag, _, _ in ERAS for p in [signal_file(m, tag)] if not os.path.isfile(p)]
    if missing:
        raise SystemExit("Missing input files:\n  " + "\n  ".join(missing))

    ROOT.EnableImplicitMT(4)
    results = {}   # results[mass][era header][(truth, l1)][weighting or "raw"]
    for mS in MASSES:
        results[mS] = {}
        for tag, era, year in ERAS:
            path = signal_file(mS, tag)
            print(f"reading {os.path.basename(path)}", file=sys.stderr, flush=True)
            results[mS][era] = process_file(path, year)

    eras = [era for _, era, _ in ERAS]

    def run3(mS, truth, l1, weighting):
        return add_columns([results[mS][era][(truth, l1)][weighting] for era in eras])

    def mass_table(truth, l1, weighting, label):
        return make_table(
            title   = f"Run 3, {WEIGHT_TEXT[weighting]}, L1: {l1}, truth matching: {'yes' if truth else 'no'}",
            caption = caption_text("{" + ", ".join(map(str, MASSES)) + "}", "The totals are summed over Run 3",
                                   weighting, truth, l1),
            label   = label,
            l1      = l1,
            headers = [(f"mS={m}", rf"$m_S={m}$") for m in MASSES],
            columns = [run3(m, truth, l1, weighting) for m in MASSES],
        )

    os.makedirs(args.outdir, exist_ok=True)

    by_era = []
    for m in MASSES:
        cols = [results[m][era][(False, "any")]["L1HLT"] for era in eras]
        by_era.append(make_table(
            title   = f"mS={m} GeV by era, {WEIGHT_TEXT['L1HLT']}, truth matching: no",
            caption = caption_text(str(m), "The last column is summed over Run 3", "L1HLT", False),
            label   = f"tab:cutflow_MH125_MS{m}_CTau{CTAU}_byEra",
            l1      = "any",
            headers = [(e, e) for e in eras] + [("Run 3", "Run 3")],
            columns = cols + [add_columns(cols)],
        ))
    write_tex(os.path.join(args.outdir, "cutflow_byEra.tex"), by_era)

    for truth, name in ((False, "cutflow_Run3"), (True, "cutflow_Run3_truth")):
        suffix = "_truth" if truth else ""
        write_tex(os.path.join(args.outdir, f"{name}.tex"),
                  [mass_table(truth, "any", w, f"tab:cutflow_MH125_CTau{CTAU}_{w}{suffix}") for w in WEIGHTINGS])

    write_tex(os.path.join(args.outdir, "cutflow_appendix_L1.tex"),
              [mass_table(truth, l1, "L1HLT",
                          f"tab:cutflow_MH125_CTau{CTAU}_L1{l1}{'_truth' if truth else ''}")
               for l1 in ("double", "notdouble") for truth in (False, True)])

    print("\nMC events in the final selection, after both prescales (no truth matching)")
    print(f"{'':<24}" + "".join(f"{e:>10}" for e in eras))
    for m in MASSES:
        for l1 in L1_SEL:
            print(f"{f'mS={m}, L1: {l1}':<24}"
                  + "".join(f"{results[m][e][(False, l1)]['raw']:>10}" for e in eras))
    print(f"\nLaTeX tables in {args.outdir}")


if __name__ == "__main__":
    main()
