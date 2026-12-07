#!/bin/bash

# Update these!
output_basedir=/eos/home-g/gkopp/LLP_Analysis/MiniTuples/v8.1/
proxypath=~/private/x509up_u101898
systematic=Nominal

# Older inputs:
# ../Ntuples_v5/InputFiles_DisplacedJet_Run2022*_v5.txt
# ../Ntuples_v5/InputFiles_DisplacedJet_Run2023*_v5.txt
# ../Ntuples_v5/InputFiles_HToSSTo4B*_L1triggers_v5.txt
# ../Ntuples_v5/Central/RAW_HToSSTo4B*_v5.txt
# ../Ntuples_v5/Central/RAW_HToSSTo4B_MH*pythia_v5.txt

# v8 ntuples: central signal, and 2022 data
for input_file in ../Ntuples_v8/InputFiles_HToSSTo4B_MH125_MS*.txt ../Ntuples_v8/InputFiles_DisplacedJet_Run2022[CDEFG]-v1_RAW_v8.txt; do

  # v8 files are small (signal: 1000 events each, data: a few thousand), so run over many per job.
  # DNN scores are added after hadd (Classifiers/AddScores.sh)
  files_per_job=100
  if [[ $input_file == *DisplacedJet* ]]; then files_per_job=20; fi
  if [[ $input_file == *Run2022C* ]]; then files_per_job=5; fi # some 2022C files have ~50k events

  filetag=`basename $input_file .txt | sed -E 's/^(InputFiles_|RAW_)//'`
  command="python3 condor_run.py -i $input_file -o $output_basedir$filetag -p $proxypath -f $filetag$systematic -u $systematic -n $files_per_job --no_scores"
  echo "Submitting job for: $input_file"
  echo "$command"
  $command

done
