# v8 DNNs (v8.1/Scores_v8), split by year, ONE WP per (year, category) for all 10 central MH125 points
# (see README.md, "v8: optimize_cuts_v8.py"). Data and signal are cached, so --optimize can be re-run alone.
# python3 optimize_cuts_v8.py --data -s v8
# python3 optimize_cuts_v8.py --signal --optimize -s v8

# with old version

# python3 optimize_cuts.py -i HToSSTo4B_125_50_CTau3000 -s FullRange_100x100_Normal_v5.3 -c -p
# python3 optimize_cuts.py -i HToSSTo4B_250_120_CTau10000 -s FullRange_100x100_Normal_v5.3 -c -p
# python3 optimize_cuts.py -i HToSSTo4B_350_160_CTau10000 -s FullRange_100x100_Normal_v5.3 -c -p
# python3 optimize_cuts.py -i HToSSTo4B_350_80_CTau500 -s FullRange_100x100_Normal_v5.3 -c -p

# with version using different signal per year (pre and post BPix)

# python3 optimize_cuts.py --sig22 HToSSTo4B_MH125_MS50_CTau3000_22.txt --sig23 HToSSTo4B_MH125_MS50_CTau3000_23.txt -s test -c -p
# python3 optimize_cuts.py --sig22 HToSSTo4B_MH250_MS120_CTau10000_22.txt --sig23 HToSSTo4B_MH250_MS120_CTau10000_23.txt -s test -c -p
# python3 optimize_cuts.py --sig22 HToSSTo4B_MH350_MS160_CTau10000_22.txt --sig23 HToSSTo4B_MH350_MS160_CTau10000_23.txt -s test -c -p
# python3 optimize_cuts.py --sig22 HToSSTo4B_MH350_MS80_CTau500_22.txt --sig23 HToSSTo4B_MH350_MS80_CTau500_23.txt -s test -c -p

python3 optimize_cuts.py --sig22 HToSSTo4B_MH125_MS50_CTau3000_22.txt --sig23 HToSSTo4B_125_50_CTau3000 -s v8 -c -p
python3 optimize_cuts.py --sig22 HToSSTo4B_MH250_MS120_CTau10000_22.txt --sig23 HToSSTo4B_250_120_CTau10000 -s v8 -c -p
python3 optimize_cuts.py --sig22 HToSSTo4B_MH350_MS160_CTau10000_22.txt --sig23 HToSSTo4B_350_160_CTau10000 -s v8 -c -p
python3 optimize_cuts.py --sig22 HToSSTo4B_MH350_MS80_CTau500_22.txt --sig23 HToSSTo4B_350_80_CTau500 -s v8 -c -p

# python3 optimize_cuts.py --sig22 HToSSTo4B_MH250_MS120_CTau10000_PU60_2022postEE --sig23 HToSSTo4B_250_120_CTau10000 -s test -c -p

# new central samples (MH125 MS15-55), produced in all four campaigns: the "22" (= preBPix) list has three lines
#   HToSSTo4B_MH125_MS15_CTau10000_22.txt:  HToSSTo4B_MH125_MS15_CTau10000_2022preEE
#                                           HToSSTo4B_MH125_MS15_CTau10000_2022postEE
#                                           HToSSTo4B_MH125_MS15_CTau10000_2023preBPix
#   HToSSTo4B_MH125_MS15_CTau10000_23.txt:  HToSSTo4B_MH125_MS15_CTau10000_2023postBPix
# python3 optimize_cuts.py --sig22 HToSSTo4B_MH125_MS15_CTau10000_22.txt --sig23 HToSSTo4B_MH125_MS15_CTau10000_23.txt -s v8 -c -p
