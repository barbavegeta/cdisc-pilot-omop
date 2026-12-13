# ADQSADAS (ADAS-Cog) re-derived from SDTM QS and the re-derived ADSL with admiral, following the pilot ADaM
# define.xml, the SAP (sections 8.1, 8.2, 14.2, 15.1; CSR appendix) and the ADaM data guide.

ADAS_QSCAT <- "ALZHEIMER'S DISEASE ASSESSMENT SCALE"

# SAP 8.2 windows for ADAS-Cog and CIBIC+, on the ADaM study-day scale (ADY, day 1 = TRTSDT). The SAP text says
# "day = visit date - randomization date" but its table starts Week 8 at day 2 with target day 1 for baseline;
# the ADaM (AWRANGE "<=1") reads the table on the ADY scale, as here.
ADAS_WINDOWS <- tibble::tribble(
  ~AVISITN, ~AVISIT,    ~AWLO, ~AWHI, ~AWTARGET, ~AWRANGE,
  0,        "Baseline", NA,    1,     1,         "<=1",
  8,        "Week 8",   2,     84,    56,        "2-84",
  16,       "Week 16",  85,    140,   112,       "85-140",
  24,       "Week 24",  141,   NA,    168,       ">140"
)

ADSL_VARS_FOR_ADQS <- exprs(
  SITEID, SITEGR1, TRTSDT, TRTEDT, TRTP = TRT01P, TRTPN = TRT01PN, AGE, AGEGR1, AGEGR1N, RACE, RACEN, SEX,
  ITTFL, EFFFL, COMP24FL # define says EFFFL = ADSL.FASFL; ADSL has no FASFL, EFFFL is the variable meant
)

assign_window <- function(data, windows = ADAS_WINDOWS) {
  idx <- vapply(data$ADY, function(d) {
    if (is.na(d)) return(NA_integer_)
    hit <- which((is.na(windows$AWLO) | d >= windows$AWLO) & (is.na(windows$AWHI) | d <= windows$AWHI))
    if (length(hit)) hit[1] else NA_integer_
  }, integer(1))
  bind_cols(data, windows[idx, ]) %>% mutate(AWTDIFF = abs(AWTARGET - ADY), AWU = "DAYS")
}

#' @param post_dose "keep" (as the official ADaM does) or "retrieval_only" (SAP 15.1: assessments after the last
#'   dose are used only if collected at the retrieval visit, VISITNUM 201).
derive_adqsadas <- function(sdtm, adsl, post_dose = c("keep", "retrieval_only")) {
  post_dose <- match.arg(post_dose)
  qs <- sdtm$qs %>%
    filter(QSCAT == ADAS_QSCAT) %>%
    select(STUDYID, USUBJID, QSSEQ, QSTESTCD, QSTEST, QSSTRESN, QSBLFL, VISIT, VISITNUM, QSDTC)

  adqs <- qs %>%
    derive_vars_merged(
      dataset_add = adsl, new_vars = ADSL_VARS_FOR_ADQS, by_vars = exprs(STUDYID, USUBJID),
      filter_add = NULL
    ) %>%
    filter(USUBJID %in% adsl$USUBJID) %>%
    mutate(
      PARAMCD = QSTESTCD,
      PARAM = str_to_title(QSTEST),
      PARAMN = if_else(PARAMCD == "ACTOT", 15, as.numeric(str_sub(PARAMCD, 6, 7))),
      # define: AVAL = QS.QSSTRESN. QS ACTOT is already the SAP 14.2 total (items 1,2,4-8,11-14, prorated
      # when up to 3 items are missing), so it is taken as is.
      AVAL = QSSTRESN,
      ABLFL = QSBLFL
    ) %>%
    derive_vars_dt(new_vars_prefix = "A", dtc = QSDTC) %>%
    derive_vars_dy(reference_date = TRTSDT, source_vars = exprs(ADT)) %>%
    assign_window() %>%
    mutate(candidate = !is.na(AVISITN) & (post_dose == "keep" | is.na(TRTEDT) | ADT <= TRTEDT | VISITNUM == 201))

  # SAP 8.2: one assessment per window, closest to the target day; on a tie the earlier one
  adqs <- adqs %>%
    restrict_derivation(
      derivation = derive_var_extreme_flag,
      args = params(
        by_vars = exprs(USUBJID, PARAMCD, AVISITN), order = exprs(AWTDIFF, ADY, QSSEQ),
        new_var = ANL01FL, mode = "first"
      ),
      filter = candidate %in% TRUE
    ) %>%
    derive_var_base(by_vars = exprs(USUBJID, PARAMCD), source_var = AVAL, new_var = BASE)

  # SAP 8.1 / data guide: LOCF for ACTOT only, carrying forward only the analysed (ANL01FL = Y) records,
  # into every post-baseline window without one. The carried record keeps its own VISIT, ADT, ADY and QSSEQ.
  expected <- adsl %>%
    select(STUDYID, USUBJID) %>%
    mutate(PARAMCD = "ACTOT") %>%
    cross_join(ADAS_WINDOWS %>% filter(AVISITN > 0) %>% select(AVISITN))
  adsl_cols <- names(ADSL_VARS_FOR_ADQS)
  adsl_cols[adsl_cols == ""] <- vapply(ADSL_VARS_FOR_ADQS[adsl_cols == ""], rlang::as_label, "")
  carried <- c("PARAM", "PARAMN", "VISIT", "VISITNUM", "ADT", "ADY", "QSSEQ", "BASE", adsl_cols)
  locf <- adqs %>%
    filter(PARAMCD == "ACTOT", ANL01FL %in% "Y") %>%
    select(STUDYID, USUBJID, PARAMCD, AVISITN, AVAL, all_of(carried)) %>%
    derive_locf_records(
      dataset_ref = expected, by_vars = exprs(STUDYID, USUBJID, PARAMCD), order = exprs(AVISITN),
      keep_vars = rlang::syms(carried)
    ) %>%
    filter(DTYPE %in% "LOCF") %>%
    select(-any_of(c("AVISIT", "AWLO", "AWHI", "AWTARGET", "AWRANGE"))) %>%
    left_join(ADAS_WINDOWS, by = "AVISITN") %>%
    mutate(AWTDIFF = abs(AWTARGET - ADY), AWU = "DAYS", ANL01FL = "Y")

  bind_rows(adqs %>% mutate(DTYPE = NA_character_), locf) %>%
    mutate(
      # define: CHG = AVAL - BASE, PCHG = 100 * CHG / BASE, post-baseline records only
      CHG = if_else(ABLFL %in% "Y", NA_real_, AVAL - BASE),
      PCHG = if_else(ABLFL %in% "Y" | BASE == 0, NA_real_, 100 * CHG / BASE)
    ) %>%
    select(
      STUDYID, SITEID, SITEGR1, USUBJID, TRTSDT, TRTEDT, TRTP, TRTPN, AGE, AGEGR1, AGEGR1N, RACE, RACEN, SEX,
      ITTFL, EFFFL, COMP24FL, AVISIT, AVISITN, VISIT, VISITNUM, ADY, ADT, PARAM, PARAMCD, PARAMN, AVAL, BASE,
      CHG, PCHG, ABLFL, ANL01FL, DTYPE, AWRANGE, AWTARGET, AWTDIFF, AWLO, AWHI, AWU, QSSEQ
    ) %>%
    arrange(USUBJID, PARAMN, AVISITN, ADY, QSSEQ)
}

#' Comparison key for ADQSADAS: observed records by QSSEQ; the one carried-forward record per subject, parameter
#' and window as "LOCF". Official records overwritten by the pilot's LOCF step (DTYPE = LOCF but ANL01FL blank)
#' are observed records, so they key on their QSSEQ and meet their observed counterpart here.
adqsadas_key <- function(data) {
  data %>% mutate(RECORD = if_else(DTYPE %in% "LOCF" & ANL01FL %in% "Y", "LOCF", as.character(QSSEQ)))
}
