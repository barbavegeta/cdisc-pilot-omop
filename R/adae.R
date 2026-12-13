# ADAE re-derived from SDTM AE and the re-derived ADSL with admiral, following the pilot ADaM define.xml
# comments (and the pilot's adae.sas where the define is ambiguous).

ADSL_VARS_FOR_ADAE <- exprs(
  SITEID, TRTA = TRT01A, TRTAN = TRT01AN, AGE, AGEGR1, AGEGR1N, RACE, RACEN, SEX, SAFFL, TRTSDT, TRTEDT
)

# define CQ01NAM: AEDECOD contains APPLICATION/DERMATITIS/ERYTHEMA/BLISTER, or the SOC is skin and
# subcutaneous tissue disorders other than cold sweat, hyperhidrosis and alopecia
derm_event <- function(aedecod, aebodsys) {
  str_detect(aedecod, "APPLICATION|DERMATITIS|ERYTHEMA|BLISTER") |
    (aebodsys == "SKIN AND SUBCUTANEOUS TISSUE DISORDERS" &
      !aedecod %in% c("COLD SWEAT", "HYPERHIDROSIS", "ALOPECIA"))
}

# first-occurrence flags: among treatment-emergent records (plus `extra`), first by ASTDT then AESEQ
flag_first <- function(data, new_var, by_extra = NULL, extra = TRUE) {
  restrict_derivation(
    data,
    derivation = derive_var_extreme_flag,
    args = params(
      by_vars = c(exprs(USUBJID), by_extra),
      order = exprs(ASTDT, AESEQ),
      new_var = !!enexpr(new_var),
      mode = "first",
      false_value = NA_character_
    ),
    filter = TRTEMFL == "Y" & !!enexpr(extra)
  )
}

derive_adae <- function(sdtm, adsl) {
  sdtm$ae %>%
    derive_vars_merged(dataset_add = adsl, new_vars = ADSL_VARS_FOR_ADAE, by_vars = exprs(STUDYID, USUBJID)) %>%
    # define ASTDT: AESTDTC; a missing day is imputed as 01 (flag 'D'); a missing month is not imputed
    derive_vars_dt(
      new_vars_prefix = "AST", dtc = AESTDTC, highest_imputation = "D", date_imputation = "first",
      flag_imputation = "date"
    ) %>%
    derive_vars_dt(new_vars_prefix = "AEN", dtc = AEENDTC, highest_imputation = "n") %>%
    derive_vars_dy(reference_date = TRTSDT, source_vars = exprs(ASTDT, AENDT)) %>%
    # define ADURN = AENDT - ASTDT + 1; ADURU = 'DAY' when ADURN is present
    mutate(
      ADURN = as.numeric(AENDT - ASTDT + 1),
      ADURU = if_else(!is.na(ADURN), "DAY", NA_character_),
      # define TRTEMFL: 'Y' if ASTDT >= TRTSDT > missing, otherwise 'N'
      TRTEMFL = if_else(!is.na(ASTDT) & !is.na(TRTSDT) & ASTDT >= TRTSDT, "Y", "N"),
      CQ01NAM = if_else(derm_event(AEDECOD, AEBODSYS), "DERMATOLOGIC EVENTS", NA_character_)
    ) %>%
    flag_first(AOCCFL) %>%
    flag_first(AOCCSFL, exprs(AEBODSYS)) %>%
    flag_first(AOCCPFL, exprs(AEBODSYS, AEDECOD)) %>%
    flag_first(AOCC02FL, extra = AESER == "Y") %>%
    flag_first(AOCC03FL, exprs(AEBODSYS), extra = AESER == "Y") %>%
    flag_first(AOCC04FL, exprs(AEBODSYS, AEDECOD), extra = AESER == "Y") %>%
    # define says "Subset to CQ01NAM=''", a typo: adae.sas subsets to CQ01NAM='DERMATOLOGIC EVENTS'
    flag_first(AOCC01FL, extra = CQ01NAM %in% "DERMATOLOGIC EVENTS") %>%
    select(
      STUDYID, SITEID, USUBJID, TRTA, TRTAN, AGE, AGEGR1, AGEGR1N, RACE, RACEN, SEX, SAFFL, TRTSDT, TRTEDT,
      ASTDT, ASTDTF, ASTDY, AENDT, AENDY, ADURN, ADURU, AETERM, AELLT, AELLTCD, AEDECOD, AEPTCD, AEHLT, AEHLTCD,
      AEHLGT, AEHLGTCD, AEBODSYS, AESOC, AESOCCD, AESEV, AESER, AESCAN, AESCONG, AESDISAB, AESDTH, AESHOSP,
      AESLIFE, AESOD, AEREL, AEACN, AEOUT, AESEQ, TRTEMFL, AOCCFL, AOCCSFL, AOCCPFL, AOCC02FL, AOCC03FL,
      AOCC04FL, CQ01NAM, AOCC01FL
    ) %>%
    arrange(USUBJID, AESEQ)
}
