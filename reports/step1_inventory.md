# Step 1: inventory of the CDISC Pilot 01 SDTM and ADaM datasets

Source: [cdisc-org/sdtm-adam-pilot-project](https://github.com/cdisc-org/sdtm-adam-pilot-project) at commit `667511d4b183`, © CDISC, used under the CDISC Terms of Use. All figures below are computed by `cdisc-omop inventory` from the downloaded files; no subject-level data are shown.

- SDTM: CDISC SDTM 3.1.2, Define-XML 1.0.0 (ODM 1.2), created 2012-03-15T11:09:08
- ADaM: CDISC ADaM 2.1, Define-XML 1.0.0 with draft analysis results metadata, created 2012-10-18T17:33:04

## Source files in the CDISC repository

| local folder (data/raw/) | repository folder | n_files | files |
|---|---|---|---|
| adam | updated-pilot-submission-package/900172/m5/datasets/cdiscpilot01/analysis/adam/datasets | 12 | adae.xpt, adlbc.xpt, adlbh.xpt, adlbhy.xpt, adqsadas.xpt, adqscibc.xpt, adqsnpix.xpt, adsl.xpt, adtte.xpt, advs.xpt, dataguide.pdf, define.xml |
| adam | updated-pilot-submission-package/900172/m5/datasets/cdiscpilot01/analysis/adam/programs | 2 | adae.sas, at14-5-02.sas |
| docs | (root) | 3 | CDISC.Pilot Project Data.Website Disclaimer.v1.pdf, README.md, sdtmadampilotprojectreport.pdf |
| docs | updated-pilot-submission-package/900172/m5/53-clin-stud-rep/535-rep-effic-safety-stud/5351-stud-rep-contr/cdiscpilot01 | 1 | cdiscpilot01.pdf |
| sdtm | updated-pilot-submission-package/900172/m5/datasets/cdiscpilot01/tabulations/sdtm | 24 | ae.xpt, blankcrf.pdf, cm.xpt, define.xml, dm.xpt, ds.xpt, ex.xpt, lb.xpt, mh.xpt, qs.xpt, relrec.xpt, sc.xpt, se.xpt, suppae.xpt, suppdm.xpt, suppds.xpt, supplb.xpt, sv.xpt, ta.xpt, te.xpt, ti.xpt, ts.xpt, tv.xpt, vs.xpt |

Not fetched: Dataset-JSON copies of every dataset, define.html/XSL renderings, and `reference-ranges/lab1_0_1refrangesampledata.xpt`, which is an HTML '404 Not Found' page saved under an .xpt name.

## 1. Datasets and row counts

### SDTM (22 datasets, 294,677 records)

| dataset | label | class | rows | subjects | columns | record level (define.xml Structure) |
|---|---|---|---|---|---|---|
| TA | Trial Arms | Trial Design | 8 |  | 10 | One record per planned Element per Arm |
| TE | Trial Elements | Trial Design | 7 |  | 7 | One record per planned Element |
| TI | Trial Inclusion/ Exclusion Criteria | Trial Design | 31 |  | 6 | One record per I/E criterion |
| TS | Trial Summary | Trial Design | 33 |  | 6 | One record per trial summary parameter value |
| TV | Trial Visits | Trial Design | 21 |  | 9 | One record per planned Visit per Arm |
| DM | Demographics | Special Purpose | 306 | 306 | 25 | One record per subject |
| SE | Subject Elements | Special Purpose | 752 | 306 | 9 | One record per actual Element per subject |
| SV | Subject Visits | Special Purpose | 3,559 | 306 | 8 | One record per actual visit per subject |
| CM | Concomitant Medications | Interventions | 7,510 | 229 | 21 | One record per recorded medication occurrence or constant-dosing interval per subject |
| EX | Exposure | Interventions | 591 | 254 | 17 | One record per constant dosing interval per subject |
| AE | Adverse Events | Events | 1,191 | 225 | 35 | One record per adverse event per subject |
| DS | Disposition | Events | 596 | 306 | 13 | One record per disposition status or protocol milestone per subject |
| MH | Medical History | Events | 1,818 | 254 | 19 | One record per medical history event per subject |
| LB | Laboratory Tests Results | Findings | 59,580 | 254 | 23 | One record per analyte per planned time point number per time point reference per visit per subject |
| QS | Questionnaires | Findings | 121,749 | 254 | 20 | One record per questionnaire per question per time point per visit per subject |
| SC | Subject Characteristics | Findings | 254 | 254 | 14 | One record per characteristic per subject |
| VS | Vital Signs | Findings | 29,643 | 254 | 24 | One record per vital sign measurement per time point per visit per subject |
| RELREC | Related Records | Relationship | 234 | 95 | 7 | One record per related record, group of records or datasets |
| SUPPAE | Supplemental Qualifiers for AE | Relationship | 1,191 | 225 | 10 | One record per IDVAR, IDVARVAL, and QNAM value per subject |
| SUPPDM | Supplemental Qualifiers for DM | Relationship | 1,197 | 254 | 10 | One record per IDVAR, IDVARVAL, and QNAM value per subject |
| SUPPDS | Supplemental Qualifiers for DS | Relationship | 3 | 3 | 10 | One record per IDVAR, IDVARVAL, and QNAM value per subject |
| SUPPLB | Supplemental Qualifiers for LB | Relationship | 64,403 | 254 | 10 | One record per IDVAR, IDVARVAL, and QNAM value per subject |

### ADaM (10 datasets, 212,321 records)

| dataset | label | class | rows | subjects | columns | record level (define.xml Structure) |
|---|---|---|---|---|---|---|
| ADSL | Subject-Level Analysis | ADSL | 254 | 254 | 48 | one record per subject |
| ADAE | Adverse Events Analysis Dataset | ADAE | 1,191 | 225 | 55 | one record per subject per adverse event |
| ADLBC | Analysis Dataset Lab Blood Chemistry | BDS | 74,264 | 254 | 46 | one record per subject per parameter per analysis visit |
| ADLBH | Analysis Dataset Lab Hematology | BDS | 49,932 | 254 | 46 | one record per subject per parameter per analysis visit |
| ADLBHY | Analysis Dataset Lab Hy's Law | BDS | 9,954 | 254 | 43 | one record per subject per parameter per analysis visit |
| ADQSADAS | ADAS-Cog Analysis | BDS | 12,463 | 254 | 40 | one record per subject per parameter per analysis visit per analysis date |
| ADQSCIBC | CIBIC+ Analysis | BDS | 730 | 236 | 36 | one record per subject per parameter per analysis visit per analysis date |
| ADQSNPIX | NPI-X Item Analysis Data | BDS | 31,140 | 254 | 41 | one record per subject per parameter per analysis visit per analysis date |
| ADTTE | AE Time To 1st Derm. Event Analysis | BDS | 254 | 254 | 26 | one record per subject per parameter |
| ADVS | Vital Signs Analysis Dataset | BDS | 32,139 | 254 | 34 | one record per subject per parameter per analysis visit per analysis timepoint |

Files not valid UTF-8 (read as Windows-1252): TS. Every dataset's columns match its define.xml variable list.

## 2. Subjects by arm

DM holds 306 subjects, 52 of them screen failures; the 254 randomised subjects form ADSL. Randomised arm (ARM, rows) against actual arm (ACTARM, columns):

| ARM (randomised) | Placebo | Screen Failure | Xanomeline High Dose | Xanomeline Low Dose | Total |
|---|---|---|---|---|---|
| Placebo | 86 | 0 | 0 | 0 | 86 |
| Screen Failure | 0 | 52 | 0 | 0 | 52 |
| Xanomeline High Dose | 0 | 0 | 72 | 12 | 84 |
| Xanomeline Low Dose | 0 | 0 | 0 | 84 | 84 |
| Total | 86 | 52 | 72 | 96 | 306 |

12 randomised subjects have ACTARM different from ARM in DM. In ADSL, TRT01A differs from TRT01P for 0 subjects; the ADaM define.xml comment on TRT01A reads: "TRT01A=TRT01P, i.e., no difference between actual and randomized treatment in this study."

ADSL populations by planned treatment (subjects with flag = Y):

| TRT01P | subjects | SAFFL | ITTFL | EFFFL | COMP8FL | COMP16FL | COMP24FL | TRT01A_differs |
|---|---|---|---|---|---|---|---|---|
| Placebo | 86 | 86 | 86 | 79 | 74 | 68 | 60 | 0 |
| Xanomeline High Dose | 84 | 84 | 84 | 74 | 56 | 37 | 30 | 0 |
| Xanomeline Low Dose | 84 | 84 | 84 | 81 | 60 | 42 | 28 | 0 |
| Total | 254 | 254 | 254 | 234 | 190 | 147 | 118 | 0 |

## 3. Visits and epochs

Planned visits (TV) and the number of subjects with each visit in SV:

| VISITNUM | VISIT | VISITDY | TVSTRL | subjects (SV) | SV records |
|---|---|---|---|---|---|
| 1 | SCREENING 1 | -7 | Start of Screen Epoch | 306 | 306 |
| 2 | SCREENING 2 | -1 | Start of Visitnum 3 - 24H | 254 | 254 |
| 3 | BASELINE | 1 | (Just Before) Start of Treatment Epoch | 254 | 254 |
| 3.5 | AMBUL ECG PLACEMENT | 13 | Start of Visitnum  4 - 24H | 208 | 208 |
| 4 | WEEK 2 | 14 | End of Visitnum  3 + 2W | 254 | 254 |
| 5 | WEEK 4 | 28 | End of Visitnum  3 + 4W | 228 | 228 |
| 6 | AMBUL ECG REMOVAL | 30 | End of Visitnum  5 + 1D | 203 | 203 |
| 7 | WEEK 6 | 42 | End of Visitnum  3 + 6W | 213 | 213 |
| 8 | WEEK 8 | 56 | End of Visitnum  3 + 8W | 190 | 190 |
| 8.1 | WEEK 10 (T) | 70 | End of Visitnum  8 + 2W | 156 | 156 |
| 9 | WEEK 12 | 84 | End of Visitnum  3 + 12W | 174 | 174 |
| 9.1 | WEEK 14 (T) | 98 | End of Visitnum  9 + 2W | 141 | 141 |
| 10 | WEEK 16 | 112 | End of Visitnum  3 + 16W | 147 | 147 |
| 10.1 | WEEK 18 (T) | 126 | End of Visitnum  10 + 2W | 124 | 124 |
| 11 | WEEK 20 | 140 | End of Visitnum  3 + 20W | 132 | 132 |
| 11.1 | WEEK 22 (T) | 154 | End of Visitnum  11 + 2W | 112 | 112 |
| 12 | WEEK 24 | 168 | End of Visitnum  3 + 24W | 118 | 118 |
| 13 | WEEK 26 | 182 | End of Visitnum  3 + 26W | 111 | 111 |
| 101 | AE FOLLOW-UP |  | When subject is terminated early, with followup visit scheduled by site | 74 | 74 |
| 201 | RETRIEVAL | 168 | If subject stopped treatment early, before Visitnum 12, then Retrieval occurs End of Visitnum 3 + 24W | 38 | 38 |
| 501 | Rash followup |  | If subject experienced rash, then Rash Followup occurs at End of last study visit + 2W | 0 | 0 |
|  | UNSCHEDULED (16 VISITNUM values) |  | not in TV | 89 | 122 |

Planned elements and epochs per arm (TA, TE) with subjects who had each element (SE):

| ARMCD | ARM | TAETORD | EPOCH | ETCD | ELEMENT | TABRANCH | TESTRL | TEDUR | subjects (SE) |
|---|---|---|---|---|---|---|---|---|---|
| Pbo | Placebo | 1 | Screening | SCRN | Screen | Randomized to Placebo | Informed consent |  | 306 |
| Pbo | Placebo | 2 | Treatment | PBO | Placebo |  | Administration of first dose | P26W | 86 |
| Xan_Hi | Xanomeline High Dose | 1 | Screening | SCRN | Screen | Randomized to High Dose | Informed consent |  | 306 |
| Xan_Hi | Xanomeline High Dose | 2 | Treatment | HIS | High_Start |  | Administration of first dose | P2W | 84 |
| Xan_Hi | Xanomeline High Dose | 3 | Treatment | HIM | High_Middle |  | Administration of first dose (from patches supplied at Visit 4) | P22W | 74 |
| Xan_Hi | Xanomeline High Dose | 4 | Treatment | HIE | High_End |  | Administration of first dose (from patches supplied at Visit 12) | P2W | 28 |
| Xan_Lo | Xanomeline Low Dose | 1 | Screening | SCRN | Screen | Randomized to Low Dose | Informed consent |  | 306 |
| Xan_Lo | Xanomeline Low Dose | 2 | Treatment | LO | Low |  | Administration of first dose | P26W | 84 |

SE elements not planned in TA:

| ETCD | ELEMENT | subjects |
|---|---|---|
| FOLO | Follow_up | 87 |
| UNPLAN |  | 3 |

EPOCH appears only in: SDTM TA. No subject-level domain carries EPOCH; a record's epoch can only be inferred from its date against the subject's SE element dates.

## 4. Entity levels

### SDTM

| dataset | define.xml keys | rows duplicating a key | identifiers | topic_variable | dup. USUBJID+--SEQ | VISITNUM values |
|---|---|---|---|---|---|---|
| TA | STUDYID, ARMCD, TAETORD | 0 | STUDYID, DOMAIN | ARMCD |  |  |
| TE | STUDYID, ETCD | 0 | STUDYID, DOMAIN | ETCD |  |  |
| TI | STUDYID, IETESTCD | 0 | STUDYID, DOMAIN | IETESTCD |  |  |
| TS | STUDYID, TSPARMCD, TSSEQ | 0 | STUDYID, DOMAIN, TSSEQ | TSPARMCD |  |  |
| TV | STUDYID, VISITNUM | 0 | STUDYID, DOMAIN, VISITNUM | VISITNUM |  | 21 |
| DM | STUDYID, USUBJID | 0 | STUDYID, DOMAIN, USUBJID | SUBJID |  |  |
| SE | STUDYID, USUBJID, ETCD | 0 | STUDYID, DOMAIN, USUBJID, SESEQ | ETCD | 0 |  |
| SV | STUDYID, USUBJID, VISITNUM | 1 | STUDYID, DOMAIN, USUBJID, VISITNUM | VISITNUM |  | 36 |
| CM | STUDYID, USUBJID, CMTRT, CMSTDTC | 6,429 | STUDYID, DOMAIN, USUBJID, VISITNUM, CMSEQ | CMTRT | 0 | 15 |
| EX | STUDYID, USUBJID, EXTRT, EXSTDTC | 0 | STUDYID, DOMAIN, USUBJID, VISITNUM, EXSEQ | EXTRT | 0 | 3 |
| AE | STUDYID, USUBJID, AETERM, AESTDTC, AESEQ | 0 | STUDYID, DOMAIN, USUBJID, AESEQ | AETERM | 0 |  |
| DS | STUDYID, USUBJID, DSDECOD, DSSTDTC | 0 | STUDYID, DOMAIN, USUBJID, VISITNUM, DSSEQ | DSTERM | 0 | 18 |
| MH | STUDYID, USUBJID, MHTERM, MHSTDTC | 1 | STUDYID, DOMAIN, USUBJID, VISITNUM, MHSEQ | MHTERM | 0 | 1 |
| LB | STUDYID, USUBJID, LBTESTCD, VISITNUM | 0 | STUDYID, DOMAIN, USUBJID, VISITNUM, LBSEQ | LBTESTCD | 0 | 27 |
| QS | STUDYID, USUBJID, QSTESTCD, VISITNUM | 0 | STUDYID, DOMAIN, USUBJID, VISITNUM, QSSEQ | QSTESTCD | 0 | 17 |
| SC | STUDYID, USUBJID, SCTESTCD | 0 | STUDYID, DOMAIN, USUBJID, SCSEQ | SCTESTCD | 0 |  |
| VS | STUDYID, USUBJID, VSTESTCD, VISITNUM, VSTPTNUM | 0 | STUDYID, DOMAIN, USUBJID, VISITNUM, VSSEQ | VSTESTCD | 0 | 16 |
| RELREC | STUDYID, RDOMAIN, USUBJID, IDVAR, IDVARVAL, RELID, RELTYPE | 0 | STUDYID, RDOMAIN, USUBJID | RELID |  |  |
| SUPPAE | STUDYID, RDOMAIN, USUBJID, IDVAR, IDVARVAL, QNAM | 0 | STUDYID, RDOMAIN, USUBJID | QNAM |  |  |
| SUPPDM | STUDYID, RDOMAIN, USUBJID, IDVAR, IDVARVAL, QNAM | 0 | STUDYID, RDOMAIN, USUBJID | QNAM |  |  |
| SUPPDS | STUDYID, RDOMAIN, USUBJID, IDVAR, IDVARVAL, QNAM | 0 | STUDYID, RDOMAIN, USUBJID | QNAM |  |  |
| SUPPLB | STUDYID, RDOMAIN, USUBJID, IDVAR, IDVARVAL, QNAM | 0 | STUDYID, RDOMAIN, USUBJID | QNAM |  |  |

### ADaM

| dataset | record level | define.xml keys | rows duplicating a key | PARAMCD | AVISIT | derived rows (DTYPE) | ABLFL=Y | ANL01FL=Y | link to SDTM |
|---|---|---|---|---|---|---|---|---|---|
| ADSL | one record per subject | USUBJID | 0 |  |  |  |  |  |  |
| ADAE | one record per subject per adverse event | USUBJID, AETERM, ASTDT, AESEQ | 0 |  |  |  |  |  | AESEQ |
| ADLBC | one record per subject per parameter per analysis visit | USUBJID, PARAMCD, AVISIT, LBSEQ | 0 | 36 | 12 |  | 4,527 | 10,947 | LBSEQ |
| ADLBH | one record per subject per parameter per analysis visit | USUBJID, PARAMCD, AVISIT, LBSEQ | 0 | 34 | 12 |  | 2,982 | 7,291 | LBSEQ |
| ADLBHY | one record per subject per parameter per analysis visit | USUBJID, PARAMCD, AVISIT, LBSEQ |  | 6 | 9 |  | 1,512 |  |  |
| ADQSADAS | one record per subject per parameter per analysis visit per analysis date | USUBJID, PARAMCD, AVISIT, ADT | 0 | 15 | 4 | LOCF 241 | 3,807 | 12,103 | QSSEQ |
| ADQSCIBC | one record per subject per parameter per analysis visit per analysis date | USUBJID, PARAMCD, AVISIT, ADT | 0 | 1 | 3 | LOCF 168 |  | 705 | QSSEQ |
| ADQSNPIX | one record per subject per parameter per analysis visit per analysis date | USUBJID, PARAMCD, AVISIT, ADT | 26 | 14 | 15 | AVERAGE 468 | 3,555 | 30,153 | QSSEQ |
| ADTTE | one record per subject per parameter | USUBJID, PARAMCD | 0 | 1 |  |  |  |  | SRCSEQ |
| ADVS | one record per subject per parameter per analysis visit per analysis timepoint | USUBJID, PARAMCD, AVISIT, ATPT | 6,812 | 6 | 12 |  | 2,783 | 22,279 | VSSEQ |

A blank cell under 'rows duplicating a key' means a define.xml key variable is not in the dataset.

## 5. Controlled terminology and coding dictionaries

define.xml attaches a codelist or dictionary to 102 SDTM and 232 ADaM variables. Define-XML 1.0 carries submission values only (no NCI C-codes), so links to CDISC Controlled Terminology are by value, not by code.

External dictionaries:

| standard | dataset | variable | dictionary | distinct values | blank rows |
|---|---|---|---|---|---|
| SDTM | CM | CMDECOD | WHODRUG 200604 | 34 | 0 |
| SDTM | CM | CMCLAS | WHODRUG 200604 | 10 | 0 |
| SDTM | AE | AELLT | MEDDRA 8.0 | 326 | 0 |
| SDTM | AE | AEDECOD | MEDDRA 8.0 | 242 | 0 |
| SDTM | AE | AEHLT | MEDDRA 8.0 | 242 | 0 |
| SDTM | AE | AEHLGT | MEDDRA 8.0 | 242 | 0 |
| SDTM | AE | AEBODSYS | MEDDRA 8.0 | 23 | 0 |
| SDTM | AE | AESOC | MEDDRA 8.0 | 23 | 0 |
| SDTM | MH | MHLLT | MEDDRA 8.0 | 617 | 254 |
| SDTM | MH | MHDECOD | MEDDRA 8.0 | 486 | 254 |
| SDTM | MH | MHHLT | MEDDRA 8.0 | 486 | 254 |
| SDTM | MH | MHHLGT | MEDDRA 8.0 | 486 | 254 |
| SDTM | MH | MHBODSYS | MEDDRA 8.0 | 26 | 254 |
| ADAM | ADAE | AELLT | MedDRA 8.0 | 326 | 0 |
| ADAM | ADAE | AEDECOD | MedDRA 8.0 | 242 | 0 |
| ADAM | ADAE | AEHLT | MedDRA 8.0 | 242 | 0 |
| ADAM | ADAE | AEHLGT | MedDRA 8.0 | 242 | 0 |
| ADAM | ADAE | AEBODSYS | MedDRA 8.0 | 23 | 0 |
| ADAM | ADAE | AESOC | MedDRA 8.0 | 23 | 0 |

Masked dictionary levels: SDTM AE AEHLT (100% of non-blank, e.g. HLT_0617); AEHLGT (100% of non-blank, e.g. HLGT_0152); SDTM MH MHTERM (86% of non-blank, e.g. VERBATIM_0135); MHHLT (100% of non-blank, e.g. HLT_0493); MHHLGT (100% of non-blank, e.g. HLGT_0593); ADAM ADAE AEHLT (100% of non-blank, e.g. HLT_0617); AEHLGT (100% of non-blank, e.g. HLGT_0152). Only LLT, PT and SOC text are real MedDRA terms; HLT and HLGT are not available, and the MedDRA code variables are empty (section 7).


315 variables use enumerated codelists; 5 have data values outside their codelist (after trimming whitespace):

| standard | dataset | variable | codelist | codelist items | distinct values | values_not_in_codelist |
|---|---|---|---|---|---|---|
| ADAM | ADSL | BMIBLGR1 | BMICAT | 3 | 3 | >=30 |
| ADAM | ADLBC | AVISIT | AVISIT | 16 | 12 | . |
| ADAM | ADLBH | AVISIT | AVISIT | 16 | 12 | . |
| ADAM | ADLBH | LBNRIND | LBNRIND | 3 | 4 | ABNORMAL |
| ADAM | ADQSNPIX | PARAM | PARAM_ADQSNPIX | 14 | 14 | NPI-X Item B (Hallucination)  Score |

The full per-variable table is `reports/inventory/ct_usage.csv`.

## 6. Endpoints

| endpoint | role | SDTM QS.QSCAT | QSTESTCD | QS rows | subjects | score in QS | score rows | QSDRVFL=Y | ADaM | PARAMCD | PARAMCD rows | AVISIT | derived rows (DTYPE) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ADAS-Cog (11) | primary efficacy | ALZHEIMER'S DISEASE ASSESSMENT SCALE | 15 | 12,241 | 254 | ACTOT | 818 | 818 | ADQSADAS | ACTOT | 1,040 | Baseline; Week 8; Week 16; Week 24 | LOCF 241 |
| CIBIC+ | primary efficacy | CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+) | 1 | 562 | 236 | CIBIC | 562 | 0 | ADQSCIBC | CIBICVAL | 730 | Week 8; Week 16; Week 24 | LOCF 168 |
| NPI-X | secondary efficacy | NEUROPSYCHIATRIC INVENTORY - REVISED (NPI-X) | 61 | 71,200 | 254 | NPTOT | 2,360 | 2,360 | ADQSNPIX | NPTOTMN | 468 | Baseline; Weeks 4-24 | AVERAGE 468 |

Analysis-parameter rows by analysis visit in ADaM:

| endpoint | adam_dataset | avisitn | avisit | rows | anl01fl_rows | dtype_rows |
|---|---|---|---|---|---|---|
| ADAS-Cog (11) | ADQSADAS | 0 | Baseline | 254 | 254 |  |
| ADAS-Cog (11) | ADQSADAS | 8 | Week 8 | 271 | 254 | LOCF 34 |
| ADAS-Cog (11) | ADQSADAS | 16 | Week 16 | 258 | 254 | LOCF 106 |
| ADAS-Cog (11) | ADQSADAS | 24 | Week 24 | 257 | 254 | LOCF 101 |
| CIBIC+ | ADQSCIBC | 8 | Week 8 | 251 | 233 |  |
| CIBIC+ | ADQSCIBC | 16 | Week 16 | 240 | 236 | LOCF 85 |
| CIBIC+ | ADQSCIBC | 24 | Week 24 | 239 | 236 | LOCF 83 |
| NPI-X | ADQSNPIX | 0 | Baseline | 254 | 254 | AVERAGE 254 |
| NPI-X | ADQSNPIX | 98 | Weeks 4-24 | 214 | 214 | AVERAGE 214 |

Analysis results metadata (ADaM define.xml) for these displays:

| display_id | display_label | analysis_datasets | selection_criteria |
|---|---|---|---|
| Table_14-3.01 | Primary Endpoint Analysis: ADAS-Cog - Summary at Week 24 - LOCF (Efficacy Population) | ADQSADAS | [ EFFFL="Y" and ANL01FL="Y" and AVISIT="Week 24" and PARAMCD="ATOT" ] |
| Table_14-3.02 | Primary Endpoint Analysis: CIBIC+ - Summary at Week 24 - LOCF (Efficacy Population) | ADQSCIBC | [ EFFFL="Y" and ANL01FL="Y" and AVISIT="Week 24" and PARAMCD="CIBICVAL" ] |
| Table_14-3.12 | Mean NPI-X total score from Weeks 4 through Week 24 - Windowed (Efficacy Population) | ADQSNPIX | [ EFFFL="Y" and PARAMCD="NPTOTMN" and AVISIT="Weeks 4-24" and ANL01FL="Y" ] |

All QS categories:

| QSCAT | rows | tests | subjects | visits |
|---|---|---|---|---|
| ALZHEIMER'S DISEASE ASSESSMENT SCALE | 12,241 | 15 | 254 | 11 |
| CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+) | 562 | 1 | 236 | 10 |
| DISABILITY ASSESSMENT FOR DEMENTIA (DAD) | 32,920 | 40 | 254 | 11 |
| MINI-MENTAL STATE | 1,524 | 6 | 254 | 1 |
| MODIFIED HACHINSKI ISCHEMIC SCORE | 3,302 | 13 | 254 | 1 |
| NEUROPSYCHIATRIC INVENTORY - REVISED (NPI-X) | 71,200 | 61 | 254 | 16 |

## 7. Inconsistencies between define.xml and the data

- Table_14-3.01: selection criteria names PARAMCD 'ATOT', which ADQSADAS does not contain (criteria `[ EFFFL="Y" and ANL01FL="Y" and AVISIT="Week 24" and PARAMCD="ATOT" ]`).
- Table_14-6.01: parameter list names PARAMCD 'POLICHR', which ADLBC, ADLBH, ADSL does not contain.
- Table_14-6.02: parameter list names PARAMCD 'POLICHR', which ADLBC, ADLBH, ADSL does not contain.
- Table_14-6.03: parameter list names PARAMCD '_POLICHR', which ADLBC, ADLBH, ADSL does not contain.
- Table_14-6.04: parameter list names PARAMCD 'POLICHR', which ADLBC, ADLBH, ADSL does not contain.
- Table_14-6.05: parameter list names PARAMCD 'POLICHR', which ADLBC, ADLBH, ADSL does not contain.
- ADAM define.xml: codelist values padded with a non-breaking space in SEX, Y_BLANK.
- SDTM TA: variables present but empty in every row: TATRANS.
- SDTM TI: variables present but empty in every row: TIRL.
- SDTM TV: variables present but empty in every row: ARMCD; ARM.
- SDTM DM: variables present but empty in every row: RFICDTC.
- SDTM AE: variables present but empty in every row: AELLTCD; AEPTCD; AEHLTCD; AEHLGTCD; AEBDSYCD; AESOCCD; AEACN.
- SDTM RELREC: variables present but empty in every row: RELTYPE.
- SDTM SUPPDM: variables present but empty in every row: IDVAR; IDVARVAL.
- SDTM SUPPDS: variables present but empty in every row: QEVAL.
- ADAM ADAE: variables present but empty in every row: AELLTCD; AEPTCD; AEHLTCD; AEHLGTCD; AESOCCD; AEACN.
- SDTM AE: values replaced by masked tokens: AEHLT (100% of non-blank, e.g. HLT_0617); AEHLGT (100% of non-blank, e.g. HLGT_0152).
- SDTM MH: values replaced by masked tokens: MHTERM (86% of non-blank, e.g. VERBATIM_0135); MHHLT (100% of non-blank, e.g. HLT_0493); MHHLGT (100% of non-blank, e.g. HLGT_0593).
- ADAM ADAE: values replaced by masked tokens: AEHLT (100% of non-blank, e.g. HLT_0617); AEHLGT (100% of non-blank, e.g. HLGT_0152).

## 8. OMOP vocabularies needed and their licensing

Status: **free** = Athena download with a free account; **licensed** = Athena releases it only to holders of a third-party licence; **not_in_omop** = no OMOP vocabulary exists. Distinct-value counts come from the SDTM data.

| vocabulary | status | used_for | pilot_coding | source values | notes |
|---|---|---|---|---|---|
| Gender | free | person.gender_concept_id | CDISC CT (SEX) | DM.SEX 2 values | OMOP-generated; F/M map 1:1. |
| Race | free | person.race_concept_id | CDISC CT (RACE) | DM.RACE 4 values | OMOP Race (CDC categories); the four pilot values have direct equivalents. |
| Ethnicity | free | person.ethnicity_concept_id | CDISC CT (ETHNIC) | DM.ETHNIC 2 values | Hispanic or Latino / Not Hispanic or Latino. |
| Visit | free | visit_occurrence.visit_concept_id | sponsor-defined visit schedule (TV) | SV.VISIT 36 values | Every trial visit becomes an outpatient-type visit; the planned-visit identity (VISITNUM/VISIT) has no vocabulary and survives only as visit_source_value. |
| Type Concept | free | *_type_concept_id | n/a |  | Provenance concepts (e.g. case report form, derived value). |
| MedDRA | licensed | AE and MH terms as source concepts, mapped via 'Maps to' to SNOMED | MedDRA 8.0 (define.xml ExternalCodeList); the code variables AELLTCD, AEPTCD, AEHLTCD, AEHLGTCD, AEBDSYCD, AESOCCD are present but empty, so only term text is available | AE.AEDECOD 242 values; AE.AEBODSYS 23 values; AE.AELLT 326 values; MH.MHDECOD 486 values | Athena shows MedDRA only after proof of an MSSO licence. Free MSSO subscriptions are for organisations (regulators; non-profit or non-commercial organisations such as educational institutions and direct patient care providers), one per organisation; no category covers a private individual. Licensing gap; the AE/MH mapping is designed without MedDRA. |
| SNOMED | free | condition_occurrence / observation concepts for AE and MH (fallback without MedDRA), routes, qualifiers (severity, seriousness, outcome), disposition events, assessment-scale concepts | n/a (target vocabulary) | AE.AEDECOD 242 values; MH.MHDECOD 486 values; EX.EXROUTE 1 values; CM.CMROUTE 13 values; DS.DSDECOD 12 values | Free in SNOMED International member countries, including the UK. Without MedDRA, PT text must be matched to SNOMED by name and synonym, then reviewed by hand. Assessment scales in the Athena SNOMED vocabulary - ADAS (273269001, standard; not the cognitive subscale (11)), NPI Questionnaire (1231514008; not NPI-X), Hachinski ischemia score (273499007), MMSE (273617000); nothing for CIBIC+ or DAD. |
| LOINC | free | measurement_concept_id for LB, VS and (where they exist) QS instruments | CDISC CT test codes (LBTESTCD, VSTESTCD); sponsor QSTESTCD; no LBLOINC variable | LB.LBTESTCD 43 values; VS.VSTESTCD 6 values; QS.QSCAT 6 values | Lab and vital-sign tests need a manual CDISC-to-LOINC map (specimen, property and method are not all recorded). For the questionnaires, the Athena LOINC vocabulary has the MMSE (72107-6) but no ADAS-Cog, CIBIC+, NPI-X, DAD or Hachinski codes. |
| UCUM | free | unit_concept_id | CDISC CT UNIT submission values (e.g. GI/L, TI/L, fmol(Fe)) | LB.LBSTRESU 11 values; VS.VSSTRESU 5 values | CDISC unit strings are not UCUM codes (GI/L -> 10*9/L); a small manual unit map is needed. |
| RxNorm | free | drug_concept_id for xanomeline (EX) and coded concomitant medications (CM) | EXTRT free text; CMDECOD = WHODrug preferred name | EX.EXTRT 2 values; CM.CMDECOD 34 values | Xanomeline is an RxNorm Ingredient (RXCUI 2694828, active since the November 2024 RxNorm release, added with the oral xanomeline/trospium combination). No transdermal xanomeline product exists in RxNorm, so the patch maps at Ingredient level (concept 1735454) with route recorded separately. Placebo is also an RxNorm Ingredient (RXCUI 8375, concept 19047135). |
| RxNorm Extension | free | drug concepts not in RxNorm (non-US products among verbatim CM terms) | verbatim | CM.CMTRT 310 values | OMOP-built extension of RxNorm. |
| ATC | free | classification only (CMCLAS is ATC level-1 text) | WHODrug ATC level 1 text | CM.CMCLAS 10 values | Classification concepts, not standard; CMCLAS carries only the anatomical main group name. |
| WHODrug | not_in_omop | CM coding dictionary | WHODRUG 200604 (define.xml ExternalCodeList) | CM.CMDECOD 34 values | No WHODrug vocabulary in the OMOP vocabularies (no build folder in OHDSI/Vocabulary-v5.0). UMC subscriptions are organisational and priced; the only no-charge category is national pharmacovigilance centres. The pilot carries WHODrug names but no WHODrug codes, so CM maps by name to RxNorm; most CM records are UNCODED anyway. |
| CDISC | free | source concepts for CDISC controlled terminology values (non-standard; some map to standard) | CDISC CT submission values; define.xml 1.0 carries no NCI C-codes | DS.DSDECOD 12 values; EX.EXROUTE 1 values; EX.EXDOSFRM 1 values; AE.AESEV 3 values; AE.AEOUT 3 values | In OMOP since the v20240830 release (NCI Metathesaurus CDISC source, 29,018 concepts, all non-standard, partial 'Maps to'). The pilot's codelists hold submission values only, so matching is by name, not by C-code. CDISC CT is public via NCI EVS. The vocabulary also lists questionnaire tests (for example ADAS-COG, NPI, DAD, modified Hachinski), all non-standard and with test codes that differ from the pilot's. |
| OMOP Extension | free | OMOP-created concepts where SNOMED/LOINC have none | n/a |  | Not extendable by users; study-specific concepts (arms, epochs, ADaM parameters, CIBIC+, NPI-X items) need local concepts with concept_id above 2,000,000,000. |

Evidence links per vocabulary are in `config/vocabularies.yaml` and `reports/inventory/vocabularies.csv`.

## 9. CI fixture sources

| package | version | licence | pilot_derived | notes |
|---|---|---|---|---|
| pharmaversesdtm | 1.5.0 | Apache-2.0 (DESCRIPTION 'Apache License (>= 2.0)'; GitHub licence apache-2.0) | dm, ae, cm, ds, ex, lb, mh, sv, vs, ts, suppae, suppdm, suppds | Documented as SDTM datasets "from the CDISC pilot project"; AE and LB are described as updated versions. There is no pilot QS (no ADAS-Cog, CIBIC+ or NPI-X) and no TA, TE, TV or SE, so the ADAS-Cog and trial-design fixtures must be written by hand. Other QS datasets are from other therapeutic areas; qs_metabolic (CoEQ) is restricted to not-for-profit use within pharmaverse and is not used. The Apache licence covers the package; the underlying data originate from CDISC, so fixtures derived from them keep the CDISC attribution. Used by the R tests (tests/testthat/helper-setup.R): DM, DS, SUPPDS, SV, EX, VS, MH and AE for 2 subjects per arm, the ENTCRIT subjects and 1 screen failure, selected at test time from the installed package, so no data file is committed. |
| pharmaverseadam | 1.4.0 | Apache-2.0 (DESCRIPTION 'Apache License (>= 2)'; GitHub licence apache-2.0) | none | ADaM datasets produced by running the admiral (and extension) templates on pharmaversesdtm, not the official pilot ADaM. Contains adsl, adae, adlb, advs, adcm, admh, adex and others, but no ADAS-Cog dataset. Useful as an independent admiral reference for ADSL/ADAE fixtures, not as the comparison target. |

