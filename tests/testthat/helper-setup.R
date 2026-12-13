# Loaded by testthat before the tests. Fixtures: a small subset of pharmaversesdtm (Apache-2.0, pinned in
# renv.lock), whose DM/DS/SUPPDS/SV/EX/VS/MH/AE come from the CDISC pilot, plus hand-written SC and QS records
# (pharmaversesdtm has no pilot SC or QS). No CDISC repository data is used.

root <- normalizePath(file.path("..", ".."))
for (f in c("adam_common.R", "adsl.R", "adae.R", "adqsadas.R", "compare.R", "report.R")) {
  source(file.path(root, "R", f))
}

prep <- function(x) convert_blanks_to_na(haven::zap_formats(haven::zap_label(x)))

#' Two randomised subjects per arm, the subjects with SUPPDS ENTCRIT, and one screen failure.
fixture_subjects <- function() {
  dm <- pharmaversesdtm::dm
  randomised <- dm %>%
    filter(ARMCD != "Scrnfail") %>%
    group_by(ARMCD) %>%
    arrange(USUBJID, .by_group = TRUE) %>%
    slice_head(n = 2) %>%
    pull(USUBJID)
  entcrit <- unique(pharmaversesdtm::suppds$USUBJID[pharmaversesdtm::suppds$QNAM == "ENTCRIT"])
  scrnfail <- sort(dm$USUBJID[dm$ARMCD == "Scrnfail"])[1]
  unique(c(randomised, entcrit, scrnfail))
}

#' Hand-written QS: MMSE at screening for everyone; one post-baseline ADAS-Cog and CIBIC+ record for
#' `efficacy` subjects only.
fixture_qs <- function(subjects, efficacy) {
  mmse <- tidyr::expand_grid(USUBJID = subjects, item = 1:3) %>%
    mutate(QSCAT = "MINI-MENTAL STATE", QSTESTCD = paste0("MMITM", item), QSTEST = QSTESTCD,
           QSORRES = as.character(item * 2), QSSTRESN = item * 2, VISITNUM = 1, VISIT = "SCREENING 1")
  post <- tidyr::expand_grid(
    USUBJID = efficacy,
    cat = c(ADAS_QSCAT, "CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+)")
  ) %>%
    mutate(QSCAT = cat, QSTESTCD = if_else(cat == ADAS_QSCAT, "ACTOT", "CIBIC"), QSTEST = QSTESTCD,
           QSORRES = "4", QSSTRESN = 4, VISITNUM = 8, VISIT = "WEEK 8")
  bind_rows(mmse, post) %>%
    select(-any_of(c("item", "cat"))) %>%
    mutate(STUDYID = "CDISCPILOT01", QSSEQ = row_number(), QSBLFL = NA_character_, QSDTC = "2014-03-01")
}

fixture_sdtm <- function() {
  subj <- fixture_subjects()
  pick <- function(x) prep(x) %>% filter(USUBJID %in% subj)
  sdtm <- list(
    dm = pick(pharmaversesdtm::dm), ds = pick(pharmaversesdtm::ds), suppds = pick(pharmaversesdtm::suppds),
    sv = pick(pharmaversesdtm::sv), ex = pick(pharmaversesdtm::ex), vs = pick(pharmaversesdtm::vs),
    mh = pick(pharmaversesdtm::mh), ae = pick(pharmaversesdtm::ae)
  )
  randomised <- sdtm$dm$USUBJID[sdtm$dm$ARMCD != "Scrnfail"]
  sdtm$sc <- tibble(STUDYID = "CDISCPILOT01", USUBJID = subj, SCTESTCD = "EDLEVEL", SCSTRESN = 12)
  sdtm$qs <- fixture_qs(subj, efficacy = randomised[-1])
  sdtm
}

#' Minimal ADSL for the ADQSADAS tests.
fixture_adsl <- function(usubjid, trtsdt, trtedt) {
  tibble(
    STUDYID = "TEST", USUBJID = usubjid, SITEID = "001", SITEGR1 = "001", TRTSDT = as.Date(trtsdt),
    TRTEDT = as.Date(trtedt), TRT01P = "Placebo", TRT01PN = 0, AGE = 70, AGEGR1 = "65-80", AGEGR1N = 2,
    RACE = "WHITE", RACEN = 1, SEX = "F", ITTFL = "Y", EFFFL = "Y", COMP24FL = "Y"
  )
}

#' Hand-written QS ADAS-Cog records: `days` are study days (day 1 = TRTSDT).
fixture_adas <- function(usubjid, trtsdt, days, values, visitnum, testcd = "ACTOT") {
  tibble(
    STUDYID = "TEST", USUBJID = usubjid, QSCAT = ADAS_QSCAT, QSTESTCD = testcd,
    QSTEST = if_else(testcd == "ACTOT", "ADAS-COG(11) Subscore", "WORD RECALL TASK"),
    QSSTRESN = values, VISITNUM = visitnum, VISIT = paste("VISIT", visitnum),
    QSDTC = format(as.Date(trtsdt) + days - 1),
    QSBLFL = if_else(visitnum == 3, "Y", NA_character_)
  )
}
