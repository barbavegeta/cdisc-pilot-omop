# ADSL re-derived from SDTM with admiral, following the variable comments in the pilot ADaM define.xml and
# the SAP (CSR appendix 16.1.9). Each rule is cited next to its code.

#' Pooled site (SAP 7.1): sites with fewer than 3 subjects in any planned treatment group are pooled into
#' site "900". If the pool itself still has fewer than 3 in a group, the next fewest-enrolling site is added
#' (ties broken by the lowest site number; the SAP uses a random draw, which cannot be reproduced).
derive_sitegr1 <- function(adsl) {
  arms <- sort(unique(adsl$TRT01P))
  counts <- adsl %>%
    count(SITEID, TRT01P) %>%
    complete(SITEID, TRT01P = arms, fill = list(n = 0))
  small <- counts %>% group_by(SITEID) %>% summarise(min_n = min(n), total = sum(n), .groups = "drop")
  pooled <- small$SITEID[small$min_n < 3]
  pool_ok <- function(p) {
    all((counts %>% filter(SITEID %in% p) %>% group_by(TRT01P) %>% summarise(n = sum(n)))$n >= 3)
  }
  rest <- small %>% filter(!SITEID %in% pooled) %>% arrange(total, SITEID)
  while (length(pooled) > 0 && !pool_ok(pooled) && nrow(rest) > 0) {
    pooled <- c(pooled, rest$SITEID[1])
    rest <- rest[-1, ]
  }
  adsl %>% mutate(SITEGR1 = if_else(SITEID %in% pooled, "900", SITEID))
}

#' High-dose cumulative dose (define.xml CUMDOSE): 54 mg/day to visit 4, 81 mg/day to visit 12, then 54 mg/day.
cumulative_dose <- function(trt01pn, trtsdt, trtedt, v4dt, v12dt) {
  d1 <- if_else(!is.na(v4dt) & trtedt > v4dt, as.numeric(v4dt - trtsdt + 1), as.numeric(trtedt - trtsdt + 1))
  d2 <- case_when(
    is.na(v4dt) | trtedt <= v4dt ~ 0,
    !is.na(v12dt) & trtedt > v12dt ~ as.numeric(v12dt - v4dt),
    TRUE ~ as.numeric(trtedt - v4dt)
  )
  d3 <- if_else(!is.na(v12dt) & trtedt > v12dt, as.numeric(trtedt - v12dt), 0)
  if_else(trt01pn == 81, 54 * d1 + 81 * d2 + 54 * d3, trt01pn * as.numeric(trtedt - trtsdt + 1))
}

DCREASCD_MAP <- c(
  "ADVERSE EVENT" = "Adverse Event",
  "COMPLETED" = "Completed",
  "DEATH" = "Death",
  "LACK OF EFFICACY" = "Lack of Efficacy",
  "LOST TO FOLLOW-UP" = "Lost to Follow-up",
  "PHYSICIAN DECISION" = "Physician Decision",
  "PROTOCOL VIOLATION" = "Protocol Violation",
  "STUDY TERMINATED BY SPONSOR" = "Sponsor Decision",
  "WITHDRAWAL BY SUBJECT" = "Withdrew Consent"
)

RACEN_MAP <- c("WHITE" = 1, "BLACK OR AFRICAN AMERICAN" = 2, "AMERICAN INDIAN OR ALASKA NATIVE" = 6, "ASIAN" = 7)

derive_adsl <- function(sdtm) {
  dm <- sdtm$dm
  ds <- sdtm$ds
  sv <- sdtm$sv
  ex <- sdtm$ex
  vs <- sdtm$vs
  sc <- sdtm$sc
  mh <- sdtm$mh
  qs <- sdtm$qs
  suppds <- sdtm$suppds
  by_subj <- exprs(STUDYID, USUBJID)

  # data guide: analysis datasets include only randomised subjects, not screen failures
  adsl <- dm %>%
    filter(ARMCD != "Scrnfail") %>%
    select(STUDYID, USUBJID, SUBJID, SITEID, ARM, AGE, AGEU, RACE, SEX, ETHNIC, DTHFL, RFSTDTC, RFENDTC, ARMCD) %>%
    mutate(
      TRT01P = ARM, # define: DM.ARM
      TRT01PN = unname(TRT_DOSE[TRT01P]),
      TRT01A = TRT01P, # define: "TRT01A=TRT01P, i.e., no difference between actual and randomized treatment"
      TRT01AN = TRT01PN
    )

  # TRTSDT: SV.SVSTDTC at VISITNUM 3; VISIT1DT: SV.SVSTDTC at VISITNUM 1; visit 4 / 12 dates for CUMDOSE
  for (v in list(list(3, "TRTSDT"), list(1, "VISIT1DT"), list(4, "V4DT"), list(12, "V12DT"))) {
    adsl <- adsl %>%
      derive_vars_merged(
        dataset_add = sv,
        filter_add = VISITNUM == !!v[[1]],
        new_vars = exprs(!!sym(v[[2]]) := convert_dtc_to_dt(SVSTDTC)),
        by_vars = by_subj
      )
  }

  # disposition event (DSCAT = DISPOSITION EVENT): DCDECOD, its date and visit
  adsl <- adsl %>%
    derive_vars_merged(
      dataset_add = ds,
      filter_add = DSCAT == "DISPOSITION EVENT",
      new_vars = exprs(DCDECOD = DSDECOD, DSDT = convert_dtc_to_dt(DSSTDTC), DSVISITNUM = VISITNUM),
      by_vars = by_subj
    ) %>%
    # SUPPDS ENTCRIT ("protocol entry criteria not met") splits PROTOCOL VIOLATION into I/E Not Met
    derive_var_merged_exist_flag(
      dataset_add = suppds,
      by_vars = by_subj,
      new_var = ENTCRITFL,
      condition = QNAM == "ENTCRIT"
    ) %>%
    mutate(
      DCREASCD = if_else(
        DCDECOD == "PROTOCOL VIOLATION" & ENTCRITFL %in% "Y", "I/E Not Met", unname(DCREASCD_MAP[DCDECOD])
      ),
      DISCONFL = if_else(DCREASCD != "Completed", "Y", NA_character_),
      DSRAEFL = if_else(DCREASCD == "Adverse Event", "Y", NA_character_),
      # define: VISNUMEN = DS.VISITNUM of the end of study record, with visit 13 (Week 26) reported as 12
      VISNUMEN = if_else(DSVISITNUM == 13, 12, DSVISITNUM)
    )

  # TRTEDT: EXENDTC of the last EX record; if missing and discontinued after visit 3, discontinuation date
  adsl <- adsl %>%
    derive_vars_merged(
      dataset_add = ex,
      new_vars = exprs(EXENDT = convert_dtc_to_dt(EXENDTC)),
      by_vars = by_subj,
      order = exprs(EXSEQ),
      mode = "last"
    ) %>%
    mutate(TRTEDT = if_else(is.na(EXENDT) & DSVISITNUM > 3, DSDT, EXENDT)) %>%
    derive_var_trtdurd(start_date = TRTSDT, end_date = TRTEDT) %>%
    rename(TRTDUR = TRTDURD) %>%
    mutate(
      CUMDOSE = cumulative_dose(TRT01PN, TRTSDT, TRTEDT, V4DT, V12DT),
      AVGDD = round_sas(CUMDOSE / TRTDUR, 1)
    )

  # demographics groupings (define codelists AGEGR1/AGEGR1N, RACEN)
  adsl <- adsl %>%
    mutate(
      AGEGR1N = case_when(AGE < 65 ~ 1, AGE <= 80 ~ 2, AGE > 80 ~ 3),
      AGEGR1 = c("<65", "65-80", ">80")[AGEGR1N],
      RACEN = unname(RACEN_MAP[RACE])
    ) %>%
    derive_sitegr1()

  # populations
  has_qs <- function(cat) {
    qs %>% filter(QSCAT == cat, VISITNUM > 3) %>% distinct(STUDYID, USUBJID)
  }
  adsl <- adsl %>%
    mutate(
      ITTFL = if_else(!is.na(ARMCD), "Y", "N"), # define: Y if ARMCD ne ' '
      SAFFL = if_else(ITTFL == "Y" & !is.na(TRTSDT), "Y", "N")
    ) %>%
    derive_var_merged_exist_flag(
      dataset_add = has_qs("ALZHEIMER'S DISEASE ASSESSMENT SCALE"), by_vars = by_subj, new_var = ADASFL,
      condition = TRUE
    ) %>%
    derive_var_merged_exist_flag(
      dataset_add = has_qs("CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+)"), by_vars = by_subj,
      new_var = CIBICFL, condition = TRUE
    ) %>%
    mutate(
      EFFFL = if_else(SAFFL == "Y" & ADASFL %in% "Y" & CIBICFL %in% "Y", "Y", "N"),
      RFENDT = convert_dtc_to_dt(RFENDTC)
    )
  # COMPxxFL: subject has SV.VISITNUM = v and end date >= date of visit v (define; ENDDT read as RFENDT)
  for (v in list(list(8, "COMP8FL"), list(10, "COMP16FL"), list(12, "COMP24FL"))) {
    adsl <- adsl %>%
      derive_vars_merged(
        dataset_add = sv, filter_add = VISITNUM == !!v[[1]],
        new_vars = exprs(VDT = convert_dtc_to_dt(SVSTDTC)), by_vars = by_subj
      ) %>%
      mutate(!!sym(v[[2]]) := if_else(!is.na(VDT) & RFENDT >= VDT, "Y", "N")) %>%
      select(-VDT)
  }

  # baseline characteristics
  adsl <- adsl %>%
    derive_vars_merged(
      dataset_add = vs, filter_add = VSTESTCD == "HEIGHT" & VISITNUM == 1,
      new_vars = exprs(HEIGHTBL = round_sas(VSSTRESN, 1)), by_vars = by_subj
    ) %>%
    derive_vars_merged(
      dataset_add = vs, filter_add = VSTESTCD == "WEIGHT" & VISITNUM == 3,
      new_vars = exprs(WEIGHTBL = round_sas(VSSTRESN, 1)), by_vars = by_subj
    ) %>%
    # define: HEIGHTBL/WEIGHTBL rounded to 1 decimal; BMIBL = WEIGHTBL / (HEIGHTBL/100)^2 from the rounded values.
    # A missing BMIBL stays missing: the official data put it in "<25" (SAS sorts missing below any number).
    mutate(
      BMIBL = round_sas(compute_bmi(height = HEIGHTBL, weight = WEIGHTBL), 1),
      BMIBLGR1 = case_when(BMIBL < 25 ~ "<25", BMIBL < 30 ~ "25-<30", BMIBL >= 30 ~ ">=30")
    ) %>%
    derive_vars_merged(
      dataset_add = sc, filter_add = SCTESTCD == "EDLEVEL",
      new_vars = exprs(EDUCLVL = SCSTRESN), by_vars = by_subj
    ) %>%
    derive_vars_merged(
      dataset_add = mh, filter_add = MHCAT == "PRIMARY DIAGNOSIS",
      new_vars = exprs(DISONSDT = convert_dtc_to_dt(MHSTDTC)), by_vars = by_subj
    ) %>%
    # DURDIS: months from onset to visit 1, counting both days, at 365.25/12 days a month (matches all 254)
    mutate(
      DURDIS = round_sas(as.numeric(VISIT1DT - DISONSDT + 1) / (365.25 / 12), 1),
      DURDSGR1 = if_else(DURDIS < 12, "<12", ">=12")
    ) %>%
    derive_vars_merged_summary(
      dataset_add = qs %>% filter(QSCAT == "MINI-MENTAL STATE"),
      by_vars = by_subj,
      new_vars = exprs(MMSETOT = sum(as.numeric(QSORRES), na.rm = TRUE))
    )

  adsl %>%
    select(
      STUDYID, USUBJID, SUBJID, SITEID, SITEGR1, ARM, TRT01P, TRT01PN, TRT01A, TRT01AN, TRTSDT, TRTEDT,
      TRTDUR, AVGDD, CUMDOSE, AGE, AGEGR1, AGEGR1N, AGEU, RACE, RACEN, SEX, ETHNIC, SAFFL, ITTFL, EFFFL,
      COMP8FL, COMP16FL, COMP24FL, DISCONFL, DSRAEFL, DTHFL, BMIBL, BMIBLGR1, HEIGHTBL, WEIGHTBL, EDUCLVL,
      DISONSDT, DURDIS, DURDSGR1, VISIT1DT, RFSTDTC, RFENDTC, VISNUMEN, RFENDT, DCDECOD, DCREASCD, MMSETOT
    )
}
