/* ====================================================================================================================== */
void DisplacedHcalJetAnalyzer::SetWeight(string infiletag){

	if( debug ) cout<<"DisplacedHcalJetAnalyzer::SetWeight()"<<endl;
    
	// determine weights for MC to add as a new branch to the minituples
    cout << "Getting samples weight" << endl;

    // read isData and era from the ntuple itself — reliable regardless of file naming
    if (fChain) { b_isData->GetEntry(0); b_era->GetEntry(0); currentEra_ = *era; }
    // Data era strings always begin with "Run" (e.g. "Run2022C"); MC eras do not (e.g. "2022preEE").
    // Use both isData and era as a cross-check: some older ntuples (e.g. 2022 RAW) may have isData=0.
    bool data = isData || (currentEra_.find("Run") == 0);
    bool signal = infiletag.find("CTau") != string::npos;
    cout << infiletag << " (isData=" << isData << ", era=" << currentEra_ << ", treated as data=" << data << ")" << endl;

	if( data ){
        weight = 1;
        lumi_frac = 1;
        cout << "weight --> " << weight << endl;
        return;
	}

    // MC
    // lumi in fb^-1
    double lumi = 1;
    // when process multiple years need to handle each lumi (CMS recorded lumi)
    double lumi_2022 = 34.6644,  lumi_2023 = 27.6410; // fb^-1, from brilcalc tool on 6 June 2026, agrees with HLT trigger prescale settings
    // double lumi_2022 = 38.01,  lumi_2023 = 30.12; // fb^-1, https://twiki.cern.ch/twiki/bin/view/CMSPublic/LumiPublicResults#2023_proton_proton_collisions_at
    double lumi_preEE = 7.9895; // preEE
    double lumi_postEE = 26.6749; // postEE only
    double lumi_preBPix = 17.9642; // preBPix only
    double lumi_postBPix = 9.67674; // postBPix
    // deal with luminosity from different MC samples, if year depedent. Now everything is 2023
    lumi = lumi_2022 + lumi_2023;

    // NEvents
    double NEvents_produced = GetNEventsProduced(infiletag);
    if (fChain == 0) return;
    double NEvents_Ntuple = fChain->GetEntriesFast();

    // Cross section
    double BRxSigma = 1;

    if ( !data && infiletag.find("CTau") != string::npos ) { // isSignal
        BRxSigma = GetSignalBRxSigma(infiletag);
    } else {
        // would also deal with MC background processes here, like W+jets or Z->mu, to get BRxSigma
        weight = 1.0;
        lumi_frac = 1.0;
    }
	
    // Weight for each event
	weight = BRxSigma*lumi/NEvents_produced; // weight = lumi * xsec (=# higgs) * BR (=# LLP)
    // if NEvents_produced == 1, then the filetag was not found. Instead of setting a too high weight, set event weight to 1
    if ( !data && infiletag.find("CTau") != string::npos && NEvents_produced == 1) weight = 1;
	// lumi_samplefrac  = lumiNum/lumi;
    
    // Era share of the total lumi. Samples with their own 2023preBPix (Run3Summer23) file get one share per era.
    // Older samples have no such file, so their 2022postEE file also covers the 2023preBPix lumi
    // (and any other 2023preBPix MC, e.g. background, keeps lumi_frac = 1 as before).
    has_2023preBPix_sample_ = HasSeparate2023preBPixSample(infiletag);

    if      (!data && currentEra_ == "2022preEE")    lumi_frac = lumi_preEE/lumi;
    else if (!data && currentEra_ == "2022postEE")   lumi_frac = has_2023preBPix_sample_ ? lumi_postEE/lumi
                                                                                           : (lumi_postEE + lumi_preBPix)/lumi;
    else if (!data && currentEra_ == "2023preBPix" && has_2023preBPix_sample_) lumi_frac = lumi_preBPix/lumi;
    else if (!data && currentEra_ == "2023postBPix") lumi_frac = lumi_postBPix/lumi;

    cout<<"  weight   --> "<<weight<<" (event-by-event weight components included later)"<<endl;
    cout<<"  has separate 2023preBPix sample --> "<<has_2023preBPix_sample_<<endl;
    cout<<"  lumi_frac   --> "<<lumi_frac<<endl;

	cout<<endl;

}

/* ====================================================================================================================== */
double DisplacedHcalJetAnalyzer::GetSignalBRxSigma(string infiletag){

    if( debug ) cout<<"DisplacedHcalJetAnalyzer::GetSignalBRxSigma()"<<endl;

    double H_LLP_to_xs = 52200; // fb // https://pdg.lbl.gov/2023/reviews/rpp2023-rev-higgs-boson.pdf

    // Find "MH" followed by a digit (skips "MH-125" style with hyphens in XRootD URLs)
    size_t mh_pos = string::npos;
    for (size_t p = 0; (p = infiletag.find("MH", p)) != string::npos; ++p)
        if (p+2 < infiletag.size() && isdigit(infiletag[p+2])) { mh_pos = p; break; }
    string HiggsMass = (mh_pos != string::npos) ? infiletag.substr(mh_pos+2, 3) : "0";
	double BRxSigma = H_LLP_to_xs;

	cout<<"  HiggsMass --> "<<HiggsMass<<endl;
	cout<<"  CrossSec --> "<<BRxSigma<<endl; // NB: BRxSigma before BR component

	// Branching Ratios //
	if( infiletag.find("HToSSTobbbb") != string::npos || infiletag.find("HToSSTo4B") != string::npos ) BRxSigma *= 0.01; // BR for H to LLP
	else { 
		weight = 1.0;
		cout<<"WARNING: Could not identify the proper weight value for this signal sample..."<<endl;
	}	

	cout<<"  BRxSigma --> "<<BRxSigma<<endl;

	return BRxSigma;
}

/* ====================================================================================================================== */
double DisplacedHcalJetAnalyzer::GetNEventsProduced(string infiletag){

	if( debug ) cout<<"DisplacedHcalJetAnalyzer::GetNEventsProduced()"<<endl;

    map<string, double> MCTag_to_NEvents;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000"] = 3992000; // 998000 in batch 1, 2994000 in batch 2
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000"] = 3991491; // 997090 in batch 1, 2994401 in batch 2
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500"] = 497400; // 497400 events
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000"] = 3992496; // 999100 in batch 1, 2993396 in batch 2

    // Central Samples 
    // note that -pythia is _batch1 and _pythia is _batch2
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau100000_PU60_2022postEE"] = 39929;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau100000_PU70_2022postEE"] = 39929;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau100000_Premix_2023postBPix_batch1"] = 40020;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau100000_Premix_2022preEE"] = 39364;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau100000_Premix_2023postBPix_batch2"] = 39944;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau10000_PU60_2022postEE"] = 39920;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau10000_PU70_2022postEE"] = 39920;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau10000_Premix_2023postBPix_batch1"] = 39972;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau10000_Premix_2022preEE"] = 38657;
    MCTag_to_NEvents["HToSSTo4B_MH1000_MS450_CTau10000_Premix_2023postBPix_batch2"] = 39930;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau9000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau9000_PU70_2022postEE"] = 26000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau9000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau9000_Premix_2022preEE"] = 39265;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau9000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau900_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau900_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau900_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau900_Premix_2022preEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS12_CTau900_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau15000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau15000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau15000_Premix_2023postBPix_batch1"] = 0; // Should be 40000, but DNE in v5;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau15000_Premix_2022preEE"] = 37807;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau15000_Premix_2023postBPix_batch2"] = 39000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau1500_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau1500_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau1500_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau1500_Premix_2022preEE"] = 39275;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS25_CTau1500_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau30000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau30000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau30000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau30000_Premix_2022preEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau30000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000_Premix_2022preEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS50_CTau3000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000_PU60_2022postEE"] = 39993;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000_PU70_2022postEE"] = 39993;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000_Premix_2023postBPix_batch1"] = 39992;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000_Premix_2022preEE"] = 39998;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau10000_Premix_2023postBPix_batch2"] = 39987;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau1000_PU60_2022postEE"] = 39990;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau1000_PU70_2022postEE"] = 39990;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau1000_Premix_2023postBPix_batch1"] = 0; // Should be 39994, but DNE in v5;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau1000_Premix_2022preEE"] = 34231;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau1000_Premix_2023postBPix_batch2"] = 36996;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau500_PU60_2022postEE"] = 39994;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau500_PU70_2022postEE"] = 39994;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau500_Premix_2023postBPix_batch1"] = 39994;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau500_Premix_2022preEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS120_CTau500_Premix_2023postBPix_batch2"] = 40006;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau10000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau10000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau10000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau10000_Premix_2022preEE"] = 39278;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau10000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau1000_PU60_2022postEE"] = 37000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau1000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau1000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau1000_Premix_2022preEE"] = 38566;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau1000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau500_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau500_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau500_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau500_Premix_2022preEE"] = 39283;
    MCTag_to_NEvents["HToSSTo4B_MH250_MS60_CTau500_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000_PU70_2022postEE"] = 39000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000_Premix_2023postBPix_batch1"] = 0; // Should be 40000, but DNE in v5;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000_Premix_2022preEE"] = 39277;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau10000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau1000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau1000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau1000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau1000_Premix_2022preEE"] = 37900;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau1000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau500_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau500_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau500_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau500_Premix_2022preEE"] = 38590;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS160_CTau500_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau10000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau10000_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau10000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau10000_Premix_2022preEE"] = 36410;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau10000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau1000_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau1000_PU70_2022postEE"] = 31000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau1000_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau1000_Premix_2022preEE"] = 34320;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau1000_Premix_2023postBPix_batch2"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500_PU60_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500_PU70_2022postEE"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500_Premix_2023postBPix_batch1"] = 40000;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500_Premix_2022preEE"] = 39291;
    MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500_Premix_2023postBPix_batch2"] = 40000;

    // Central Samples, high stats (MH125), ntupler datasets "CentralSignal_RAW_HToSSTo4B_*"
    // DAS: /HTo2LongLivedTo4b_MH-125_MFF-<MS>_CTau-<CTau>mm_TuneCP5_13p6TeV_pythia8/Run3Summer2*/GEN-SIM-RAW
    // N differs per campaign, so each key carries the campaign name: Run3Summer22 (2022preEE), Run3Summer22EE (2022postEE),
    // Run3Summer23 (2023preBPix), Run3Summer23BPix (2023postBPix). Keys match the input file path, e.g.
    // .../Central_RAW_HToSSTo4B_MH125_MS15_CTau3000_Run3Summer22DRPremix_v8/... (no era-less fallback key on purpose:
    // an unmatched path gives the "Could not identify the proper NEvents" warning instead of a wrong N).
    // N = DAS "nevents" of the GEN-SIM-RAW dataset (dasgoclient -query="summary dataset=<dataset>"), checked 6 Dec 2026.
    // Exception: 7 samples have a few lumis (1000 events each) missing from the final v8 ntuple lists of 7 Dec 2026. For these
    // N = DAS - 1000 * (missing lumis), i.e. the events that are in the ntuples. Go back to the DAS number if they are recovered.
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau3000_Run3Summer22DRPremix"]      = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau3000_Run3Summer22EEDRPremix"]    = 3000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau3000_Run3Summer23DRPremix"]      = 2638666; // DAS 2664666, 26 lumis missing in v8 ntuples
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau3000_Run3Summer23BPixDRPremix"]  = 1329333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau10000_Run3Summer22DRPremix"]     = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau10000_Run3Summer22EEDRPremix"]   = 3000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau10000_Run3Summer23DRPremix"]     = 2665666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS15_CTau10000_Run3Summer23BPixDRPremix"] = 1333333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau3000_Run3Summer22DRPremix"]      = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau3000_Run3Summer22EEDRPremix"]    = 3000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau3000_Run3Summer23DRPremix"]      = 2662666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau3000_Run3Summer23BPixDRPremix"]  = 1331333; // DAS 1333333, 2 lumis missing in v8 ntuples

    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau10000_Run3Summer22DRPremix"]     = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau10000_Run3Summer22EEDRPremix"]   = 2983000; // DAS 2993000, 10 lumis missing in v8 ntuples
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau10000_Run3Summer23DRPremix"]     = 2665666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS23_CTau10000_Run3Summer23BPixDRPremix"] = 1332333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau3000_Run3Summer22DRPremix"]      = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau3000_Run3Summer22EEDRPremix"]    = 2999000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau3000_Run3Summer23DRPremix"]      = 2665666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau3000_Run3Summer23BPixDRPremix"]  = 1332333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau10000_Run3Summer22DRPremix"]     =  998000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau10000_Run3Summer22EEDRPremix"]   = 2997000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau10000_Run3Summer23DRPremix"]     = 2666666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS30_CTau10000_Run3Summer23BPixDRPremix"] = 1333333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau3000_Run3Summer22DRPremix"]      = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau3000_Run3Summer22EEDRPremix"]    = 3000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau3000_Run3Summer23DRPremix"]      = 2664666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau3000_Run3Summer23BPixDRPremix"]  = 1322333; // DAS 1328333, 6 lumis missing in v8 ntuples

    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau10000_Run3Summer22DRPremix"]     = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau10000_Run3Summer22EEDRPremix"]   = 2998000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau10000_Run3Summer23DRPremix"]     = 2661666; // DAS 2666666, 5 lumis missing in v8 ntuples
    MCTag_to_NEvents["HToSSTo4B_MH125_MS40_CTau10000_Run3Summer23BPixDRPremix"] = 1333333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau3000_Run3Summer22DRPremix"]      =  998000; // DAS 1000000, 2 lumis missing in v8 ntuples
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau3000_Run3Summer22EEDRPremix"]    = 2999999;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau3000_Run3Summer23DRPremix"]      = 2664666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau3000_Run3Summer23BPixDRPremix"]  = 1333333;

    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau10000_Run3Summer22DRPremix"]     = 1000000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau10000_Run3Summer22EEDRPremix"]   = 2997000;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau10000_Run3Summer23DRPremix"]     = 2664666;
    MCTag_to_NEvents["HToSSTo4B_MH125_MS55_CTau10000_Run3Summer23BPixDRPremix"] = 1306333; // DAS 1333333, 27 lumis missing in v8 ntuples

    // MCTag_to_NEvents["LLP_MC_125_mX50_batch1"] = 998000;
    // MCTag_to_NEvents["LLP_MC_125_mX50_batch2"] = 2994000;
    // MCTag_to_NEvents["LLP_MC_250_mX120_batch1"] = 997090;
    // MCTag_to_NEvents["LLP_MC_250_mX120_batch2"] = 2994401;
    // MCTag_to_NEvents["HToSSTo4B_MH350_MS80_CTau500"] = 497400; 
    // MCTag_to_NEvents["LLP_MC_350_mX160__"] = 999100;
    // MCTag_to_NEvents["LLP_MC_350_mX160_batch2"] = 2993396;
    // MCTag_to_NEvents["ggH_HToSSTobbbb_MH-125_MS-15_CTau1000_13p6TeV"] = 1966400;

    /*
    N events from DAS, searching with "instance=prod/phys03"
    998000 events    /HToSSTo4B_MH125_MS50_CTau3000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH125_MS50_CTau3000_batch1_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    2994000 events   /HToSSTo4B_MH125_MS50_CTau3000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH125_MS50_CTau3000_batch2_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    997090 events    /HToSSTo4B_MH250_MS120_CTau10000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH250_MS120_CTau10000_batch1_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    2994401 events   /HToSSTo4B_MH250_MS120_CTau10000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH250_MS120_CTau10000_batch2_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    497400 events    /HToSSTo4B_MH350_MS80_CTau500/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH350_MS80_CTau500_batch1_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    999100 events    /HToSSTo4B_MH350_MS160_CTau10000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH350_MS160_CTau10000_batch1_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    2993396 events   /HToSSTo4B_MH350_MS160_CTau10000/lpclonglived-crab_PrivateProduction_Summer23BPix_DR_step2_RECOSIM_HToSSTo4B_MH350_MS160_CTau10000_batch2_v1-6c03a81f0d97498cab5c296ab3fa9a76/USER
    1966400 events   /ggH_HToSSTobbbb_MH-125_MS-15_CTau1000_13p6TeV/lpclonglived-crab_PrivateProduction_Summer22_DR_step2_RECOSIM_ggH_HToSSTobbbb_MH-125_MS-15_CTau1000_13p6TeV_batch1_v1-59a22edf0600a784f6c900595d24e883/USER
    /eos/uscms/store/user/lpclonglived/apresyan/privateProduction/DR/step2_RECOSIM/Run3Summer22/ggH_HToSSTobbbb_MH-125_MS-15_CTau1000_13p6TeV
    */

    double NEvents_produced = 0.0; // operator[] would insert {infiletag:0} into map, corrupting longest-match search below

    if (NEvents_produced < 1) {
        string best_key = "";
        for(map<string,double>::iterator it = MCTag_to_NEvents.begin(); it != MCTag_to_NEvents.end(); ++it){
            string key = it->first;
            if( infiletag.find(key) != string::npos && key.size() > best_key.size() ){
                best_key = key;
                NEvents_produced = it->second;
            }
        }
    }
    
    if( NEvents_produced < 1. ){
		cout<<"WARNING: Could not identify the proper NEvents value for this sample (tag "<<infiletag<<") ..."<<endl;
		NEvents_produced = 1.;
	}

	cout<<"  NEvents  --> "<<NEvents_produced<<endl;

	return NEvents_produced;
}

/* ====================================================================================================================== */
bool DisplacedHcalJetAnalyzer::HasSeparate2023preBPixSample(string infiletag){

	if( debug ) cout<<"DisplacedHcalJetAnalyzer::HasSeparate2023preBPixSample()"<<endl;

    // Samples produced in all four campaigns: Run3Summer22 (2022preEE), Run3Summer22EE (2022postEE),
    // Run3Summer23 (2023preBPix) and Run3Summer23BPix (2023postBPix). These have their own 2023preBPix file.
    // Older samples were not produced in Run3Summer23: their 2022postEE file also stands in for the 2023preBPix lumi.
    // Used for lumi_frac (SetWeight) and the DisplacedDijet35 prescale weight (GetHLT35KeepProbability)
    vector<string> samples_with_2023preBPix = {
        // Central Samples, high stats (MH125), ntupler datasets "CentralSignal_RAW_HToSSTo4B_*"
        "HToSSTo4B_MH125_MS15_CTau3000",
        "HToSSTo4B_MH125_MS15_CTau10000",
        "HToSSTo4B_MH125_MS23_CTau3000",
        "HToSSTo4B_MH125_MS23_CTau10000",
        "HToSSTo4B_MH125_MS30_CTau3000",
        "HToSSTo4B_MH125_MS30_CTau10000",
        "HToSSTo4B_MH125_MS40_CTau3000",
        "HToSSTo4B_MH125_MS40_CTau10000",
        "HToSSTo4B_MH125_MS55_CTau3000",
        "HToSSTo4B_MH125_MS55_CTau10000",
    };

    for (const string& sample : samples_with_2023preBPix) {
        if (infiletag.find(sample) != string::npos) return true;
    }
    return false;
}

/* ====================================================================================================================== */
PileupWeightHists DisplacedHcalJetAnalyzer::LoadPileupWeights(const std::string& filename) {

    if (debug) cout << "DisplacedHcalJetAnalyzer::LoadPileupWeights()" << endl;

    PileupWeightHists result;

    TFile* f = TFile::Open(filename.c_str(), "READ");
    if (!f || f->IsZombie()) {
        if( debug ) cout << "DisplacedHcalJetAnalyzer::LoadPileupWeights(): Cannot open pileup weight file: " << filename << endl;
        return result;
    }

    TH1D* h_nom   = (TH1D*)f->Get("pileup_nom");
    TH1D* h_up    = (TH1D*)f->Get("pileup_up");
    TH1D* h_down  = (TH1D*)f->Get("pileup_down");

    if (!h_nom || !h_up || !h_down) {
        if( debug ) cout << "DisplacedHcalJetAnalyzer::LoadPileupWeights(): missing histogram(s) in file: " << filename << endl;
        f->Close();
        delete f;
        return result;
    }

    result.nom  = (TH1D*)h_nom->Clone();   result.nom->SetDirectory(0);
    result.up   = (TH1D*)h_up->Clone();    result.up->SetDirectory(0);
    result.down = (TH1D*)h_down->Clone();  result.down->SetDirectory(0);

    f->Close();

    if (debug) cout << "DisplacedHcalJetAnalyzer::LoadPileupWeights(): Loaded pileup weights from " << filename << endl;
    return result;
}
