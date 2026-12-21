"""
Lifetime reweighting of signal MC: SR efficiency at a target c*tau.

Every event of a sample generated at c*tau_gen gets the lifetime weight of
Run3-HCAL-LLP-Statistics/combine_wrapper.py:127-128 (the string is built the
same way in lt_weight_expr):

    w_lt = prod_{i=0,1} (ctau_sample / ctau_target) * exp( -LLP<i>_DecayCtau * 10. * (1/ctau_target - 1/ctau_sample) )

where the c*tau values are in mm and LLP<i>_DecayCtau, the proper decay length
of LLP i, is in cm. The SR efficiency at the target lifetime is

    eps = sum_SR( weight * L1_prescale_weight * HLT_prescale_weight * w_lt ) / (sigma * BR * L)

where sigma * BR * L = 52200 fb * 0.01 * (34.6644 + 27.6410) fb^-1, the same
constants WeightsHelper.cxx uses to set weight = sigma*BR*L / N_produced. So eps
is the fraction of PRODUCED events in the SR, and eps * sigma*BR*L is exactly
the yield combine gets from sum(weight * ... * w_lt).

WHY NOT DIVIDE BY sum(weight) OVER THE TREE
NoSel does not hold every produced event. ProcessEvent() returns before filling
it for events with no reconstructed jet (Loop.cxx:23) and for events failing the
jet veto map (Loop.cxx:30). This removes 6% (0.5 m) to 22% (10 m) of events,
mostly ones where both LLPs decayed far away. The stored events therefore lean
towards short decays, and the fraction kept depends on c*tau. Dividing by the
stored sum would normalise the target lifetime to the generated lifetime's
stored fraction, biasing 10 m -> 1 m by up to ~14%. For the same reason, mean(w_lt)
over the tree is not 1 and LLP*_DecayCtau in the tree is not a pure exponential;
neither is a problem. The "Stored in NoSel" row shows the stored fraction at
each lifetime.

For tau_gen == tau_tgt, eps = (FinalAnalysisCutflow "% of All") * N_stored / N_produced,
because the cutflow's All row counts stored events only.

The stored weight_ctau_* branches are NOT used. They are -1 for every event in
v5.6 and v7 because InitializeLifetimeReweighting() declares a local
ctau_sample and never sets the member (DisplacedHcalJetAnalyzer/src/
TruthInfoHelper.cxx:420).

USAGE
    # The closure test (v5.6 central, 4 mass points x 3 eras, 0.5 m and 10 m
    # reweighted to 1 m vs generated 1 m), with a LaTeX table:
    python3 LifetimeReweight.py --v56-closure --latex

    # Any files. A file generated AT the target is the reference for the others
    # with the same mass point and era; without one, only efficiencies are shown.
    python3 LifetimeReweight.py --target 1000 --files A.root B.root ...

    # v7 private high-stats (postBPix), reweighted to 1 m (no 1 m reference)
    python3 LifetimeReweight.py --target 1000 --files /eos/.../v7/minituple_HToSSTo4B_MH*_scores.root

Output: one table with the SR efficiency of each sample at the target, its
N_eff and, if a generated reference exists, the ratio to it; then the combined
weighted-mean ratio and chi2 for points with N_eff >= --min-neff (default 20).
--verbose adds the efficiency after every cut for each sample.

DNN cuts are chosen per file from the era in its name, matching run_cutflows.sh:
preEE, postEE and 2023preBPix files get the preBPix WP1 cuts, and everything else
gets the postBPix WP1 cuts. That includes the private files with no era tag, which are
postBPix. Override them with --prebpix-cuts / --postbpix-cuts.

Signal MC only. Any file that is not recognised as signal is refused, so this
never computes an SR yield in data (see CLAUDE.md).

NOTE ON CUT DEFINITIONS
The selection strings are duplicated from FinalAnalysisCutflow.run_cutflow(),
which builds them inline. If the cuts there change, change them here too.
"""

import os
import re
import sys
import math
import argparse

import ROOT

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from FinalAnalysisCutflow import parse_filename   # noqa: E402


# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────

# WP1 cuts, (inc LJDC, depth LJDC, inc SJDC, depth SJDC). Keep in sync with
# PREBPIX_CUTS / POSTBPIX_CUTS in run_cutflows.sh.
WP1_PREBPIX  = (0.785, 0.905, 0.955, 0.925)
WP1_POSTBPIX = (0.995, 0.985, 0.975, 0.995)

# sigma*BR*L, as in DisplacedHcalJetAnalyzer/src/WeightsHelper.cxx
# (H_LLP_to_xs, the H->SS BR, and lumi_2022 + lumi_2023). Keep in sync.
SIGMA_BR_FB   = 52200.0 * 0.01
LUMI_FB       = 34.6644 + 27.6410
SIGMA_BR_LUMI = SIGMA_BR_FB * LUMI_FB

LJDC   = "(jet0_DepthTagCand == 1 && jet1_InclTagCand == 1)"
SJDC   = "(jet1_DepthTagCand == 1 && jet0_InclTagCand == 1)"
JDC_OR = f"({LJDC} || {SJDC})"


def cutflow_steps(inc_ljdc, depth_ljdc, inc_sjdc, depth_sjdc):
    """(label, incremental cut) pairs, identical to FinalAnalysisCutflow."""
    dnn_inc = (
        f"(({SJDC} && jet0_scores_inc_train80 > {inc_sjdc}) || "
        f" ({LJDC} && jet1_scores_inc_train80 > {inc_ljdc}))"
    )
    dnn_depth = (
        f"(({SJDC} && jet1_scores_depth_LLPanywhere > {depth_sjdc}) || "
        f" ({LJDC} && jet0_scores_depth_LLPanywhere > {depth_ljdc}))"
    )
    return [
        ("Trigger (L1)",   "Pass_L1SingleLLPJet == 1"),
        ("Trigger (HLT)",  "Pass_HLTDisplacedJet == 1"),
        ("Jet pT, eta",    "((jet0_Pt > 60 && abs(jet0_Eta) < 1.26 && jet1_Pt > 40 && abs(jet1_Eta) < 2.0) || "
                           " (jet1_Pt > 60 && abs(jet1_Eta) < 1.26 && jet0_Pt > 40 && abs(jet0_Eta) < 2.0))"),
        ("LJDC or SJDC",   JDC_OR),
        ("dPhi veto",      "abs(jet0_jet1_dPhi) > 0.2"),
        ("Inclusive DNN",  dnn_inc),
        ("Depth DNN (SR)", dnn_depth),
    ]


# Era tags in file names that take the preBPix DNN cuts, and the label used for each.
# 2023preBPix files exist only for samples produced in all four campaigns (the new central MH125 ones).
PREBPIX_ERAS = {"2022preEE": "preEE", "2022postEE": "postEE", "2023preBPix": "preBPix"}


def era_cuts(file_path, pre, post):
    """Pick the WP cuts and an era label from the file name."""
    name = os.path.basename(file_path)
    m = re.search(r"(2022preEE|2022postEE|2023preBPix)", name)
    if m:
        return pre, PREBPIX_ERAS[m.group(1)]   # preBPix cuts, labelled with the actual era
    return post, "postBPix"


def ctau_gen_mm(file_path):
    m = re.search(r"HToSSTo4B_(?:MH)?(\d+)_(?:MS)?(\d+)_CTau(\d+)", os.path.basename(file_path))
    if not m:
        raise ValueError(f"cannot parse mH/mS/ctau from {file_path}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def lt_weight_expr(tau_gen_mm, tau_tgt_mm):
    """
    Per-event lifetime weight, character for character the expression of
    Run3-HCAL-LLP-Statistics/combine_wrapper.py:127-128 (branch farrah-sys),
    so the two can be diffed by eye. c*tau values are in mm; LLP<i>_DecayCtau
    is in cm, hence the "* 10.". The total weight is the product of the two
    per-LLP factors. When tau_gen == tau_tgt each factor is exactly 1.
    """
    ctau_sample, ctau_target = str(tau_gen_mm), str(tau_tgt_mm)
    reweight_llp0 = "pow ( {0} / {1}, 1 ) * exp( -LLP0_DecayCtau * 10. * ( 1.0/{2} - 1.0/{3} ) )".format(ctau_sample, ctau_target, ctau_target, ctau_sample)
    reweight_llp1 = "pow ( {0} / {1}, 1 ) * exp( -LLP1_DecayCtau * 10. * ( 1.0/{2} - 1.0/{3} ) )".format(ctau_sample, ctau_target, ctau_target, ctau_sample)
    # combine_wrapper builds the formula with integer-looking strings, e.g. "500 / 1000".
    # TTree::Draw (TFormula) evaluates those in floating point; RDataFrame
    # compiles C++, where 500 / 1000 == 0 (integer division). Cast the
    # numerator so the result here equals combine's.
    reweight_llp0 = reweight_llp0.replace(f"pow ( {ctau_sample} /", f"pow ( double({ctau_sample}) /", 1)
    reweight_llp1 = reweight_llp1.replace(f"pow ( {ctau_sample} /", f"pow ( double({ctau_sample}) /", 1)
    return f"( {reweight_llp0} * {reweight_llp1} )"


def fmt_m(mm):
    return f"{mm / 1000:g}"


# ──────────────────────────────────────────────────────────────────────────────
# Per-file computation
# ──────────────────────────────────────────────────────────────────────────────

def process_file(file_path, tree_name, targets, pre_cuts, post_cuts):
    sample = parse_filename(file_path)
    if sample["kind"] != "signal":
        raise SystemExit(f"REFUSED: {os.path.basename(file_path)} is not recognised as signal MC. "
                         "This script is signal-only (SR blinding, see CLAUDE.md).")

    mH, mS, tau_gen = ctau_gen_mm(file_path)
    cuts, era = era_cuts(file_path, pre_cuts, post_cuts)
    steps = cutflow_steps(*cuts)

    rdf = ROOT.RDataFrame(tree_name, file_path)
    cols = {str(c) for c in rdf.GetColumnNames()}
    for b in ("LLP0_DecayCtau", "LLP1_DecayCtau", "weight"):
        if b not in cols:
            raise SystemExit(f"{file_path}: branch {b} missing")
    l1  = "L1_prescale_weight"  if "L1_prescale_weight"  in cols else "1.0"
    hlt = "HLT_prescale_weight" if "HLT_prescale_weight" in cols else "1.0"

    # Make sure the generated lifetime is listed so the unweighted efficiency is reported too.
    all_targets = [tau_gen] + [t for t in targets if t != tau_gen]

    rdf = rdf.Define("w_base", "(double)weight")
    rdf = rdf.Define("w_l1",   f"w_base * {l1}")
    rdf = rdf.Define("w_full", f"w_l1 * {hlt}")
    for t in all_targets:
        rdf = rdf.Define(f"wlt_{t}", lt_weight_expr(tau_gen, t))

    # weight is constant within a sample: sigma*BR*L / N_produced.
    n_ev   = rdf.Count()
    w_min  = rdf.Min("w_base")
    w_max  = rdf.Max("w_base")

    # Cumulative selections. Row 0 = every event stored in NoSel.
    res = {t: [] for t in all_targets}
    node = rdf
    levels = [("Stored in NoSel", None)] + steps
    for i, (label, cut) in enumerate(levels):
        if cut is not None:
            node = node.Filter(cut, label)
        wcol = "w_base" if i == 0 else ("w_l1" if i == 1 else "w_full")
        for t in all_targets:
            a = node.Define(f"a_{t}_{i}", f"{wcol} * wlt_{t}")
            res[t].append(dict(
                label = label,
                sa    = a.Sum(f"a_{t}_{i}"),
                saa   = a.Define(f"aa_{t}_{i}", f"a_{t}_{i}*a_{t}_{i}").Sum(f"aa_{t}_{i}"),
                n     = a.Count(),
            ))

    # Trigger the event loop once (all actions above are lazy).
    ROOT.RDF.RunGraphs([n_ev, w_min, w_max]
                       + [v for t in all_targets for r in res[t] for k, v in r.items() if k != "label"])

    wmin, wmax = w_min.GetValue(), w_max.GetValue()
    if wmax <= 0 or abs(wmax - wmin) > 1e-6 * wmax:
        raise SystemExit(f"{file_path}: 'weight' is not a positive per-sample constant "
                         f"(min {wmin}, max {wmax}); cannot infer N_produced.")
    if wmin == 1.0:
        raise SystemExit(f"{file_path}: weight == 1, i.e. the ntupler did not find N_produced "
                         "for this sample (WeightsHelper.cxx:56); the normalisation is unknown.")
    n_produced = SIGMA_BR_LUMI / wmin

    # Denominator: every PRODUCED event, sigma*BR*L, with no lifetime weight
    # (sum of the lifetime weight over all produced events is N_produced in
    # expectation). Same normalisation as combine.
    D = SIGMA_BR_LUMI
    out = dict(file=file_path, mH=mH, mS=mS, tau_gen=tau_gen, era=era, cuts=cuts,
               n_events=n_ev.GetValue(), n_produced=n_produced, rows={})
    for t in all_targets:
        rows = []
        for r in res[t]:
            sa, saa = r["sa"].GetValue(), r["saa"].GetValue()
            eps = sa / D
            # Stat error of a weighted sum, sqrt(sum w^2), over an exact denominator.
            err = math.sqrt(saa) / D
            neff = sa * sa / saa if saa > 0 else 0.0
            rows.append(dict(label=r["label"], eps=eps, err=err, n=r["n"].GetValue(), neff=neff))
        out["rows"][t] = dict(rows=rows)
    return out


# ──────────────────────────────────────────────────────────────────────────────
# Output
# ──────────────────────────────────────────────────────────────────────────────

def print_cutflows(results, targets):
    for r in results:
        print()
        print(f"### mH={r['mH']} mS={r['mS']} ctau_gen={fmt_m(r['tau_gen'])} m  [{r['era']} cuts "
              f"inc {r['cuts'][0]}/{r['cuts'][2]}, depth {r['cuts'][1]}/{r['cuts'][3]}]  "
              f"{os.path.basename(r['file'])}")
        print(f"    produced {r['n_produced']:.0f} (sigma*BR*L / weight),  stored in NoSel {r['n_events']} "
              f"({100 * r['n_events'] / r['n_produced']:.1f}%)")
        ts = list(r["rows"].keys())
        hdr = "".join(f"{'-> ' + fmt_m(t) + ' m' if t != r['tau_gen'] else 'gen ' + fmt_m(t) + ' m':>22}" for t in ts)
        print(f"    {'eff. [%] of produced':<26}{hdr}")
        for i in range(len(r["rows"][ts[0]]["rows"])):
            label = r["rows"][ts[0]]["rows"][i]["label"]
            cells = ""
            for t in ts:
                row = r["rows"][t]["rows"][i]
                cells += f"{100 * row['eps']:>13.4f} ±{100 * row['err']:>7.4f}"
            print(f"    {label:<26}{cells}")
        print(f"    {'N_eff in SR':<26}" + "".join(f"{r['rows'][t]['rows'][-1]['neff']:>22.0f}" for t in ts))


ERA_ORDER = {"preEE": 0, "postEE": 1, "preBPix": 2, "postBPix": 3}


def closure_groups(results, targets):
    """
    One group per (mH, mS, era, target): the sample generated AT the target
    (the reference, if one was given) plus every sample reweighted to it.
    Each reweighted entry gets ratio = eps_rw / eps_gen and pull = (eps_rw - eps_gen) / sigma.
    """
    groups = {}
    for r in results:
        for t in targets:
            if t not in r["rows"]:
                continue
            sr = r["rows"][t]["rows"][-1]
            key = (r["mH"], r["mS"], ERA_ORDER.get(r["era"], 9), r["era"], t)
            g = groups.setdefault(key, dict(mH=r["mH"], mS=r["mS"], era=r["era"], tgt=t, ref=None, rw=[]))
            entry = dict(gen=r["tau_gen"], eps=sr["eps"], err=sr["err"], neff=sr["neff"])
            if t == r["tau_gen"]:
                g["ref"] = entry
            else:
                g["rw"].append(entry)
    out = []
    for key in sorted(groups):
        g = groups[key]
        g["rw"].sort(key=lambda e: e["gen"])
        ref = g["ref"]
        for e in g["rw"]:
            e["ratio"] = e["ratio_err"] = e["pull"] = None
            if ref and ref["eps"] > 0 and e["eps"] > 0:
                e["ratio"]     = e["eps"] / ref["eps"]
                e["ratio_err"] = e["ratio"] * math.hypot(e["err"] / e["eps"], ref["err"] / ref["eps"])
                e["pull"]      = (e["eps"] - ref["eps"]) / math.hypot(e["err"], ref["err"])
        out.append(g)
    return out


def usable(e, ref, min_neff):
    """Enough effective events in both the reweighted and the reference sample."""
    return e["ratio"] is not None and e["neff"] >= min_neff and ref["neff"] >= min_neff


def combined(groups, min_neff):
    """Weighted-mean ratio and chi2 of the pulls, split by direction of the extrapolation."""
    summ = {}
    for g in groups:
        for e in g["rw"]:
            d = "from shorter ctau" if e["gen"] < g["tgt"] else "from longer ctau"
            s = summ.setdefault(d, dict(w=0.0, wr=0.0, chi2=0.0, n=0, excluded=0, pairs=set()))
            if not g["ref"]:
                continue            # nothing generated at the target to compare with
            if not usable(e, g["ref"], min_neff):
                s["excluded"] += 1
                continue
            w = 1.0 / e["ratio_err"] ** 2
            s["w"] += w; s["wr"] += w * e["ratio"]; s["chi2"] += e["pull"] ** 2; s["n"] += 1
            s["pairs"].add(f"{fmt_m(e['gen'])} m -> {fmt_m(g['tgt'])} m")
    return summ


def print_closure(groups, min_neff):
    has_ref = any(g["ref"] for g in groups)
    print()
    print("SR efficiency at the target lifetime  (fraction of produced events in the SR, stat. uncertainty;")
    print("N_eff = effective number of MC events after weighting)")
    print()
    hdr = f"{'mH':>4} {'mS':>4}  {'era':<9} {'sample':<22} {'SR eff [%]':>18} {'N_eff':>7}"
    if has_ref:
        hdr += f"   {'ratio to generated':>18}"
    print(hdr)
    print("-" * len(hdr))
    for g in groups:
        head = f"{g['mH']:>4} {g['mS']:>4}  {g['era']:<9} "
        pad  = " " * len(head)
        lines = []
        if g["ref"]:
            e = g["ref"]
            lines.append(f"{'generated ' + fmt_m(g['tgt']) + ' m':<22} {100*e['eps']:>9.3f} ± {100*e['err']:<6.3f} {e['neff']:>7.0f}")
        for e in g["rw"]:
            line = f"{fmt_m(e['gen']) + ' m -> ' + fmt_m(g['tgt']) + ' m':<22} {100*e['eps']:>9.3f} ± {100*e['err']:<6.3f} {e['neff']:>7.0f}"
            if g["ref"]:
                if e["ratio"] is None:
                    line += f"   {'--':>18}"
                else:
                    line += f"   {e['ratio']:>9.2f} ± {e['ratio_err']:<5.2f}"
                    if not usable(e, g["ref"], min_neff):
                        line += "  (N_eff < %d, not used)" % min_neff
            lines.append(line)
        for i, l in enumerate(lines):
            print((head if i == 0 else pad) + l)
    if not has_ref:
        return
    print()
    print(f"Combined closure (points with N_eff >= {min_neff} in both samples):")
    for d, s in sorted(combined(groups, min_neff).items()):
        if s["n"] == 0:
            print(f"  {d:<18}: no usable points ({s['excluded']} with too few events)")
            continue
        mean, err = s["wr"] / s["w"], 1.0 / math.sqrt(s["w"])
        print(f"  {d:<18}: reweighted / generated = {mean:.3f} ± {err:.3f},  chi2/ndf = {s['chi2']:.1f}/{s['n']}"
              f"   [{', '.join(sorted(s['pairs']))}; {s['excluded']} low-stat points not used]")


def print_latex(groups, min_neff):
    has_ref = any(g["ref"] for g in groups)
    print()
    print(r"\begin{table}[h!]")
    print(r"\centering")
    print(r"\begin{tabular}{rrlll" + ("l" if has_ref else "") + "}")
    print(r"\hline")
    print(r"$m_H$ [GeV] & $m_S$ [GeV] & Era & $c\tau_{\mathrm{gen}} \to c\tau_{\mathrm{target}}$ & SR efficiency [\%]"
          + (r" & Ratio to generated" if has_ref else "") + r" \\")
    print(r"\hline")
    for g in groups:
        ref = g["ref"]
        if ref and ref["neff"] < min_neff:
            continue
        rows = []
        if ref:
            rows.append((f"{fmt_m(g['tgt'])}~m (generated)", ref, None))
        for e in g["rw"]:
            if e["neff"] < min_neff:
                continue
            rows.append((f"{fmt_m(e['gen'])}~m $\\to$ {fmt_m(g['tgt'])}~m", e, e.get("ratio")))
        if (ref and len(rows) < 2) or not rows:
            continue
        for label, e, ratio in rows:
            line = (f"{g['mH']} & {g['mS']} & {g['era']} & {label} & "
                    f"${100*e['eps']:.3f} \\pm {100*e['err']:.3f}$")
            if has_ref:
                line += f" & ${ratio:.2f} \\pm {e['ratio_err']:.2f}$" if ratio is not None else " & --"
            print(line + r" \\")
        print(r"\hline")
    print(r"\end{tabular}")
    cap = (r"\caption{Lifetime reweighting closure. Signal-region efficiency (fraction of produced events) "
           r"of samples generated at $c\tau_{\mathrm{gen}}$ and reweighted to $c\tau_{\mathrm{target}}$, "
           r"compared with the sample generated at $c\tau_{\mathrm{target}}$, per data-taking period with "
           r"that period's selection. Only points with at least %d effective MC events are shown. "
           r"Uncertainties are statistical." % min_neff)
    if has_ref:
        parts = []
        for d, s in sorted(combined(groups, min_neff).items()):
            if s["n"]:
                parts.append(r"%s: $%.3f \pm %.3f$ ($\chi^2/\mathrm{ndf} = %.1f/%d$)"
                             % (d.replace("ctau", r"$c\tau$"), s["wr"] / s["w"], 1 / math.sqrt(s["w"]), s["chi2"], s["n"]))
        if parts:
            cap += r" Weighted-mean ratio of reweighted to generated efficiency, " + "; ".join(parts) + "."
    print(cap + "}")
    print(r"\label{Table:LifetimeReweightingClosure}")
    print(r"\end{table}")


# ──────────────────────────────────────────────────────────────────────────────

def _parse_args():
    p = argparse.ArgumentParser(description="SR efficiency of signal MC reweighted to a target c*tau, "
                                            "and closure against a sample generated at the target.")
    p.add_argument("--files", nargs="+", default=[], help="Signal minituples (signal only).")
    p.add_argument("--v56-closure", action="store_true",
                   help="Run the standard closure test: v5.6 central samples for MH250_MS60, MH250_MS120, "
                        "MH350_MS80, MH350_MS160 in preEE/postEE(PU60)/postBPix, generated at 0.5, 1 and "
                        "10 m, reweighted to 1 m.")
    p.add_argument("--target", nargs="+", type=int, default=[1000],
                   help="Target c*tau in mm (default: 1000). Several allowed.")
    p.add_argument("--min-neff", type=float, default=20,
                   help="Minimum effective MC events for a point to enter the combined closure and "
                        "the LaTeX table (default: 20).")
    p.add_argument("--tree", default="NoSel")
    p.add_argument("--prebpix-cuts", nargs=4, type=float, default=list(WP1_PREBPIX),
                   metavar=("INC", "DEPTH", "INC_SJDC", "DEPTH_SJDC"),
                   help="Cuts for preEE/postEE files (default: preBPix WP1).")
    p.add_argument("--postbpix-cuts", nargs=4, type=float, default=list(WP1_POSTBPIX),
                   metavar=("INC", "DEPTH", "INC_SJDC", "DEPTH_SJDC"),
                   help="Cuts for all other files (default: postBPix WP1).")
    p.add_argument("--latex", action="store_true", help="Also print the table as LaTeX.")
    p.add_argument("--verbose", action="store_true",
                   help="Also print the full per-sample cutflow (efficiency after every cut).")
    p.add_argument("--threads", type=int, default=4, help="RDataFrame threads (0 = off).")
    return p.parse_args()


V56_DIR    = "/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v5.6"
V56_MASSES = ["MH250_MS60", "MH250_MS120", "MH350_MS80", "MH350_MS160"]
V56_ERAS   = ["Premix_2022preEE", "PU60_2022postEE", "Premix_2023postBPix_pythia"]   # one file per era
V56_CTAUS  = [500, 1000, 10000]


def v56_closure_files():
    files = []
    for m in V56_MASSES:
        for e in V56_ERAS:
            for c in V56_CTAUS:
                f = f"{V56_DIR}/minituple_HToSSTo4B_{m}_CTau{c}_{e}_scores.root"
                if os.path.isfile(f):
                    files.append(f)
                else:
                    print(f"NOTE: missing {os.path.basename(f)}", file=sys.stderr)
    return files


if __name__ == "__main__":
    args = _parse_args()
    ROOT.gROOT.SetBatch(True)
    if args.threads > 0:
        ROOT.EnableImplicitMT(args.threads)

    files = list(args.files)
    if args.v56_closure:
        files += v56_closure_files()
    if not files:
        raise SystemExit("give --files and/or --v56-closure")

    for f in files:
        if "22preBPix23" in os.path.basename(f):
            raise SystemExit(f"REFUSED: {os.path.basename(f)} is a hadd of several eras; use one file per era.")

    results = [process_file(f, args.tree, args.target,
                            tuple(args.prebpix_cuts), tuple(args.postbpix_cuts))
               for f in files]
    if args.verbose:
        print_cutflows(results, args.target)
    groups = closure_groups(results, sorted(set(args.target)))
    print_closure(groups, args.min_neff)
    if args.latex:
        print_latex(groups, args.min_neff)
