#!/bin/bash

# Update these!
systematic=Nominal      # Nominal, JES_up, JES_down (data: Nominal only)
output_basedir=/eos/home-g/gkopp/LLP_Analysis/MiniTuples/v8.1_$systematic/
if [[ $systematic == Nominal ]]; then output_basedir=/eos/home-g/gkopp/LLP_Analysis/MiniTuples/v8.1/; fi
proxypath=~/private/x509up_u101898
mkdir -p $output_basedir


# v8 ntuples, 2022 and 2023 data:
# ../Ntuples_v8/InputFiles_DisplacedJet_Run2022[CDEFG]-v1_RAW_v8.txt
# ../Ntuples_v8/InputFiles_DisplacedJet_Run2023*-v*_AOD_v8.txt 

# v8 ntuples: central signal for 2022 (Run3Summer22, Run3Summer22EE) and 2023 (Run3Summer23DR, Run3Summer23BPix)
# for input_file in ../Ntuples_v8/InputFiles_HToSSTo4B_MH125_MS*.txt; do
for input_file in ../Ntuples_v8/InputFiles_DisplacedJet_Run2023C-v2_AOD_v8.txt; do

  # v8 files are small (signal: 1000 events each, data: a few thousand), so run over many per job.
  # DNN scores are added after hadd (Classifiers/AddScores.sh)
  files_per_job=100
  if [[ $input_file == *DisplacedJet* ]]; then files_per_job=20; fi
  if [[ $input_file == *Run2022C* ]]; then files_per_job=5; fi # some 2022C files have ~50k events
  if [[ $input_file == *Run2023* ]]; then files_per_job=5; fi # 2023 AOD skim files: 9k-114k events (median 35k)

  filetag=`basename $input_file .txt | sed -E 's/^(InputFiles_|RAW_)//'`
  command="python3 condor_run.py -i $input_file -o $output_basedir$filetag -p $proxypath -f $filetag$systematic -u $systematic -n $files_per_job --no_scores"
  echo "Submitting job for: $input_file"
  echo "$command"
  $command

done
