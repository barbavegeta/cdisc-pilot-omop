# Shared helpers for the ADaM re-derivation (CDISC Pilot 01).

suppressPackageStartupMessages({
  library(admiral)
  library(dplyr)
  library(tidyr)
  library(stringr)
  library(lubridate)
})

#' Read every SDTM .xpt in a folder into a named list (lower-case names), blanks converted to NA.
read_sdtm <- function(dir, domains) {
  out <- lapply(domains, function(d) {
    path <- file.path(dir, paste0(d, ".xpt"))
    x <- tryCatch(haven::read_xpt(path), error = function(e) {
      # TS.xpt holds Windows-1252 characters
      haven::read_xpt(path, encoding = "WINDOWS-1252")
    })
    convert_blanks_to_na(haven::zap_formats(haven::zap_label(x)))
  })
  names(out) <- domains
  out
}

#' Read official ADaM datasets the same way.
read_adam <- function(dir, datasets) {
  out <- lapply(datasets, function(d) {
    x <- haven::read_xpt(file.path(dir, paste0(d, ".xpt")))
    convert_blanks_to_na(haven::zap_formats(haven::zap_label(x)))
  })
  names(out) <- datasets
  out
}

# Treatment dose per arm: the pilot codes treatment by dose level (ADaM data guide, "Core Variables").
TRT_DOSE <- c("Placebo" = 0, "Xanomeline Low Dose" = 54, "Xanomeline High Dose" = 81)

#' SAS ROUND(): halves round away from zero (R's round() goes to the even digit and follows binary
#' representation, so 74.25 becomes 74.2 in R but 74.3 in SAS). The small epsilon absorbs representation error.
round_sas <- function(x, digits = 0) {
  m <- 10^digits
  sign(x) * floor(abs(x) * m + 0.5 + 1e-9) / m
}
