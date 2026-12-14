# CI fixture for the OMOP build (step 4): a small SDTM study as .xpt files, with no CDISC repository data.
# DM, SV, AE, MH, CM, EX, LB, VS, DS, SUPPDM, SUPPDS and TS are a subset of pharmaversesdtm (Apache-2.0, pinned in
# renv.lock; derived from the CDISC pilot): the testthat subjects (two randomised per arm, the SUPPDS ENTCRIT
# subjects and one screen failure). QS, SC, SE, RELREC and TI are hand-written, because pharmaversesdtm has no
# pilot versions of them. Columns the staging views read but a dataset lacks are added empty.
# Usage: Rscript R/make_ci_fixture.R [out_dir]   (default data/ci_fixture)

suppressPackageStartupMessages({
  library(dplyr)
})

args <- commandArgs(trailingOnly = TRUE)
out_dir <- if (length(args) >= 1) args[[1]] else file.path("data", "ci_fixture")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

# Some pharmaversesdtm text (TS) is Latin-1: converted to UTF-8 before trimming.
to_utf8 <- function(x) {
  bad <- !is.na(x) & !validUTF8(x)
  x[bad] <- iconv(x[bad], "latin1", "UTF-8")
  x
}

prep <- function(x) {
  x <- haven::zap_formats(haven::zap_label(x))
  mutate(x, across(where(is.character), ~ na_if(trimws(to_utf8(.x)), "")))
}

dm_all <- prep(pharmaversesdtm::dm)
randomised <- dm_all %>%
  filter(ARMCD != "Scrnfail") %>%
  group_by(ARMCD) %>%
  arrange(USUBJID, .by_group = TRUE) %>%
  slice_head(n = 2) %>%
  pull(USUBJID)
entcrit <- unique(pharmaversesdtm::suppds$USUBJID[pharmaversesdtm::suppds$QNAM == "ENTCRIT"])
scrnfail <- sort(dm_all$USUBJID[dm_all$ARMCD == "Scrnfail"])[1]
subjects <- unique(c(randomised, entcrit, scrnfail))

pick <- function(x) prep(x) %>% filter(USUBJID %in% subjects)
sdtm <- list(
  dm = pick(pharmaversesdtm::dm), sv = pick(pharmaversesdtm::sv), ae = pick(pharmaversesdtm::ae),
  mh = pick(pharmaversesdtm::mh), cm = pick(pharmaversesdtm::cm), ex = pick(pharmaversesdtm::ex),
  lb = pick(pharmaversesdtm::lb), vs = pick(pharmaversesdtm::vs), ds = pick(pharmaversesdtm::ds),
  suppdm = pick(pharmaversesdtm::suppdm), suppds = pick(pharmaversesdtm::suppds),
  ts = prep(pharmaversesdtm::ts)
)
rand <- sdtm$dm$USUBJID[sdtm$dm$ARMCD != "Scrnfail"]

# Hand-written QS: an ADAS-Cog item and total and a CIBIC+ score at baseline and week 8, MMSE item at screening.
sdtm$qs <- bind_rows(
  tidyr::expand_grid(USUBJID = rand, VISITNUM = c(3, 8)) %>%
    tidyr::crossing(tibble(
      QSCAT = c(rep("ALZHEIMER'S DISEASE ASSESSMENT SCALE", 2), "CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+)"),
      QSTESTCD = c("ACITM01", "ACTOT", "CIBIC"), QSTEST = c("WORD RECALL TASK", "ADAS-COG(11) Subscore", "CIBIC+"),
      QSDRVFL = c(NA, "Y", NA)
    )),
  tibble(USUBJID = subjects, VISITNUM = 1, QSCAT = "MINI-MENTAL STATE", QSTESTCD = "MMITM01",
         QSTEST = "WHAT IS THE (YEAR) (SEASON) (DATE) ?")
) %>%
  group_by(USUBJID) %>%
  mutate(QSSEQ = row_number()) %>%
  ungroup() %>%
  mutate(STUDYID = "CDISCPILOT01", DOMAIN = "QS", QSORRES = as.character(QSSEQ), QSSTRESN = QSSEQ,
         QSDTC = if_else(VISITNUM == 8, "2014-03-01", "2014-01-02"))

sdtm$sc <- tibble(STUDYID = "CDISCPILOT01", DOMAIN = "SC", USUBJID = subjects, SCSEQ = 1, SCTESTCD = "EDLEVEL",
                  SCTEST = "Level of Education Attained", SCORRES = "12", SCSTRESN = 12, SCDTC = "2013-12-20")

# Hand-written SE: screening, then one treatment element spanning the subject's EX records.
first_sv <- sdtm$sv %>% group_by(USUBJID) %>% summarise(SVST = min(SVSTDTC), .groups = "drop")
treat <- sdtm$ex %>%
  group_by(USUBJID) %>%
  summarise(SESTDTC = min(EXSTDTC), SEENDTC = max(coalesce(EXENDTC, EXSTDTC)), .groups = "drop") %>%
  left_join(select(sdtm$dm, USUBJID, ARMCD), by = "USUBJID") %>%
  mutate(ETCD = recode(ARMCD, Pbo = "PBO", Xan_Lo = "LO", Xan_Hi = "HIS"), SESEQ = 2)
sdtm$se <- bind_rows(
  first_sv %>% left_join(treat %>% select(USUBJID, TRST = SESTDTC), by = "USUBJID") %>%
    transmute(USUBJID, SESEQ = 1, ETCD = "SCRN", ELEMENT = "Screen", SESTDTC = SVST, SEENDTC = coalesce(TRST, SVST)),
  treat %>% transmute(USUBJID, SESEQ, ETCD, ELEMENT = ETCD, SESTDTC, SEENDTC)
) %>% mutate(STUDYID = "CDISCPILOT01", DOMAIN = "SE")

# Hand-written RELREC: each subject's first AE linked to its disposition event.
first_ae <- sdtm$ae %>% group_by(USUBJID) %>% slice_min(AESEQ, n = 1) %>% ungroup()
disp <- sdtm$ds %>% filter(DSCAT == "DISPOSITION EVENT") %>% select(USUBJID, DSSEQ)
pairs <- inner_join(first_ae %>% select(USUBJID, AESEQ), disp, by = "USUBJID") %>% mutate(RELID = paste0("R", row_number()))
sdtm$relrec <- bind_rows(
  pairs %>% transmute(USUBJID, RDOMAIN = "AE", IDVAR = "AESEQ", IDVARVAL = as.character(AESEQ), RELID),
  pairs %>% transmute(USUBJID, RDOMAIN = "DS", IDVAR = "DSSEQ", IDVARVAL = as.character(DSSEQ), RELID)
) %>% mutate(STUDYID = "CDISCPILOT01", RELTYPE = NA_character_)

sdtm$ti <- tibble(STUDYID = "CDISCPILOT01", DOMAIN = "TI", IETESTCD = c("INCL01", "EXCL01"),
                  IETEST = c("Hand-written inclusion criterion", "Hand-written exclusion criterion"),
                  IECAT = c("INCLUSION", "EXCLUSION"))

# Columns read by dbt/models/staging that a dataset may lack: added empty.
needed <- list(
  dm = c("SUBJID", "SITEID", "COUNTRY", "AGE", "AGEU", "SEX", "RACE", "ETHNIC", "ARMCD", "ARM", "ACTARMCD", "ACTARM",
         "RFSTDTC", "RFENDTC", "RFXSTDTC", "RFXENDTC", "RFPENDTC", "DTHDTC", "DTHFL", "STUDYID"),
  sv = c("VISITNUM", "VISIT", "VISITDY", "SVSTDTC", "SVENDTC"),
  ae = c("AESEQ", "AETERM", "AEDECOD", "AEPTCD", "AEBODSYS", "AESOC", "AESEV", "AESER", "AEREL", "AEOUT", "AESCAN",
         "AESCONG", "AESDISAB", "AESDTH", "AESHOSP", "AESLIFE", "AESOD", "AESTDTC", "AEENDTC"),
  mh = c("MHSEQ", "MHTERM", "MHDECOD", "MHCAT", "MHSEV", "MHSTDTC", "MHDTC", "VISITNUM"),
  cm = c("CMSEQ", "CMTRT", "CMDECOD", "CMINDC", "CMCLAS", "CMDOSE", "CMDOSU", "CMDOSFRQ", "CMROUTE", "CMSTDTC",
         "CMENDTC", "VISITNUM"),
  ex = c("EXSEQ", "EXTRT", "EXDOSE", "EXDOSU", "EXDOSFRM", "EXDOSFRQ", "EXROUTE", "EXSTDTC", "EXENDTC", "VISITNUM"),
  lb = c("LBSEQ", "LBTESTCD", "LBTEST", "LBCAT", "LBORRES", "LBORRESU", "LBSTRESC", "LBSTRESN", "LBSTRESU",
         "LBSTNRLO", "LBSTNRHI", "LBDTC", "VISITNUM"),
  vs = c("VSSEQ", "VSTESTCD", "VSTEST", "VSPOS", "VSLOC", "VSORRES", "VSORRESU", "VSSTRESN", "VSSTRESU", "VSSTAT",
         "VSDTC", "VISITNUM"),
  qs = c("QSSEQ", "QSCAT", "QSSCAT", "QSTESTCD", "QSTEST", "QSORRES", "QSSTRESN", "QSSTRESU", "QSDRVFL", "QSDTC",
         "VISITNUM"),
  sc = c("SCSEQ", "SCTESTCD", "SCTEST", "SCORRES", "SCSTRESN", "SCDTC"),
  ds = c("DSSEQ", "DSTERM", "DSDECOD", "DSCAT", "DSSTDTC", "VISITNUM"),
  se = c("SESEQ", "ETCD", "ELEMENT", "SESTDTC", "SEENDTC"),
  relrec = c("RDOMAIN", "IDVAR", "IDVARVAL", "RELID"),
  suppdm = c("QNAM", "QLABEL", "QVAL"),
  suppds = c("IDVAR", "IDVARVAL", "QNAM", "QLABEL", "QVAL"),
  ts = c("TSSEQ", "TSPARMCD", "TSPARM", "TSVAL"),
  ti = c("IETESTCD", "IETEST", "IECAT")
)
numeric_vars <- c("AGE", "VISITNUM", "VISITDY", "CMDOSE", "EXDOSE", "LBSTRESN", "LBSTNRLO", "LBSTNRHI", "VSSTRESN",
                  "QSSTRESN", "SCSTRESN", "TSSEQ")

for (name in names(sdtm)) {
  x <- sdtm[[name]]
  for (v in needed[[name]]) {
    if (!v %in% names(x)) x[[v]] <- if (v %in% numeric_vars || grepl("SEQ$", v)) NA_real_ else NA_character_
  }
  haven::write_xpt(x, file.path(out_dir, paste0(name, ".xpt")), version = 5, name = toupper(name))
}
cat(sprintf("wrote %d SDTM datasets for %d subjects to %s\n", length(sdtm), length(subjects), out_dir))
