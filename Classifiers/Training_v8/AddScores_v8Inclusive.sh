#!/bin/bash
# Score all v8.1 data with the v8 inclusive DNNs (one model per year), for the v8 depth training.
# Output goes to v8.1/Scores_v8Inclusive/ (-o), so the production minituple_data_<era>_scores.root files are not touched.
# No depth model (-d): it does not exist yet, and the depth training only needs jet{0,1}_scores_inc_train80.
# Run from Classifiers/, in tmux, with the venv active:  ./Training_v8/AddScores_v8Inclusive.sh
# Output size is about that of the production _scores files (~100 GB for 2022+2023).

V81=/eos/cms/store/group/phys_exotica/HCAL_LLP/MiniTuples/v8.1
OUT=$V81/Scores_v8Inclusive/
MODELS=Training_v8                      # runner-v8.py saves its models here
CONST=Evaluate/norm_constants_v4.csv    # identical to Archive/norm_constants_v7.csv used in the training

for year in 2022 2023; do
    if [ ! -f $MODELS/inclusive_model_v8_${year}.keras ]; then
        echo "Missing $MODELS/inclusive_model_v8_${year}.keras: run Training_v8/runner-v8.py first"; exit 1
    fi
done

echo "Adding v8 inclusive scores to v8.1 data -> $OUT"

echo "2022 RAW"
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2022Cv1.root -t NoSel -i $MODELS/inclusive_model_v8_2022.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2022Dv1.root -t NoSel -i $MODELS/inclusive_model_v8_2022.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2022Ev1.root -t NoSel -i $MODELS/inclusive_model_v8_2022.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2022Fv1.root -t NoSel -i $MODELS/inclusive_model_v8_2022.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2022Gv1.root -t NoSel -i $MODELS/inclusive_model_v8_2022.keras -c $CONST -m filewrite -o $OUT

echo "2023 RAW"
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Cv1.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Cv2.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Cv3.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Cv4.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Dv1.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT
python3 Evaluate/ScoresToEventBased_iterate.py -f $V81/minituple_data_2023Dv2.root -t NoSel -i $MODELS/inclusive_model_v8_2023.keras -c $CONST -m filewrite -o $OUT

echo "Done. Next: cd Training_v8 && python3 runner-v8-depth.py --check"
