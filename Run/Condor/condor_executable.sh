#!/bin/bash

echo "RUNNING"
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')\n"

# ----- Read Inputs ----- #

echo "Reading inputs and setting user proxy..."

BASE_DIR=$1
myproxy=$2
filetag=$3
uncert=$4
shift 4
ds_in="$@"  # Read multuple input files

# Proxy
export X509_USER_PROXY=$myproxy
voms-proxy-info -all
voms-proxy-info -all -file $myproxy

echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')\n"

# ----- Create Minituple ----- #
echo "Unzipping PileupWeights Maps..."
unzip PileupWeights_Run3.zip > /dev/null

echo "Unzipping Jet Veto Maps..."
unzip JetVetoMaps_Run3.zip > /dev/null

echo "Unpacking and compiling executable..."
unzip DisplacedHcalJetAnalyzer.zip > /dev/null

cd DisplacedHcalJetAnalyzer/
source compile.sh
cd ../

echo "Exporting LD_LIBRARY_PATH..."
export LD_LIBRARY_PATH=$(root-config --libdir):$LD_LIBRARY_PATH

echo "Creating minituple..."
echo "  - Infile: $ds_in"
echo "  -Filetag: $filetag"
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')\n"

echo "Running executable..."
echo "DisplacedHcalJetAnalyzer/exe/DisplacedHcalJetAnalyzer $filetag $uncert $ds_in"
DisplacedHcalJetAnalyzer/exe/DisplacedHcalJetAnalyzer $filetag $uncert $ds_in

echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')\n"

# ----- Add scores ----- #

# Set by condor_run.py --no_scores. Many jobs loading python packages from AFS at once crash (Bus error), so for large
# submissions the scores are added to the hadded files instead
if [ "$ADD_SCORES" == "0" ]; then
    echo "Skipping DNN scores (ADD_SCORES=0)"
    sleep 5
    exit 0
fi

echo "Setting up DNN environment..."

echo "Unpacking classifier information:"
unzip Classifiers.zip > /dev/null

source ${BASE_DIR}/Classifiers/VirtualEnvs/keras2pt13pt1/bin/activate
pip3 install wrapt
pip3 install awkward
pip3 install zipp

echo "Evaluating DNN..."
# preBPix eras (data 2022 + 2023C; MC 2022preEE, 2022postEE, 2023preBPix) --> cat12 models; postBPix --> cat3
# v8 central MC paths use campaign names: Run3Summer22 / Run3Summer22EE / Run3Summer23DR are preBPix (Run3Summer23BPixDR is not matched)
if echo "$ds_in" | grep -qE "Run2022|Run2023C|2022preEE|2022postEE|2023preBPix|Run3Summer22|Run3Summer23DR"; then
    DNN_DEPTH="Evaluate/depth_model_v7_cat12.keras"
    DNN_INCL="Evaluate/inclusive_model_v7_cat12.keras"
else
    DNN_DEPTH="Evaluate/depth_model_v7_cat3.keras"
    DNN_INCL="Evaluate/inclusive_model_v7_cat3.keras"
fi
echo "  - DNN models: $DNN_DEPTH, $DNN_INCL"
python3 Evaluate/ScoresToEventBased_iterate.py -f minituple_$filetag.root -t NoSel -d $DNN_DEPTH -i $DNN_INCL -c Evaluate/norm_constants_v4.csv -m filewrite

echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')\n"

sleep 5
