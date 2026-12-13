# Step 2: re-derive ADSL, ADAE and ADQSADAS from the CDISC Pilot 01 SDTM with admiral, compare them with the
# official ADaM datasets and write reports/step2_adam_comparison.md.
# Run from the repository root after `uv run cdisc-omop fetch`:  Rscript R/run_step2.R

for (f in c("adam_common.R", "adsl.R", "adae.R", "adqsadas.R", "compare.R", "report.R")) source(file.path("R", f))

raw <- "data/raw"
out_data <- "data/derived/adam"
dir.create(file.path(out_data, "diffs"), recursive = TRUE, showWarnings = FALSE)
dir.create("reports/step2", recursive = TRUE, showWarnings = FALSE)

sdtm <- read_sdtm(file.path(raw, "sdtm"), c("dm", "ds", "suppds", "sv", "ex", "vs", "sc", "mh", "qs", "ae"))
official <- read_adam(file.path(raw, "adam"), c("adsl", "adae", "adqsadas"))

derived <- list()
derived$ADSL <- derive_adsl(sdtm)
derived$ADAE <- derive_adae(sdtm, derived$ADSL)
derived$ADQSADAS <- derive_adqsadas(sdtm, derived$ADSL)

for (d in names(derived)) {
  haven::write_xpt(derived[[d]], file.path(out_data, paste0(tolower(d), ".xpt")), version = 5, name = d)
}

results <- list(
  ADSL = compare_adam(derived$ADSL, official$adsl, "USUBJID"),
  ADAE = compare_adam(derived$ADAE, official$adae, c("USUBJID", "AESEQ")),
  ADQSADAS = compare_adam(
    adqsadas_key(derived$ADQSADAS), adqsadas_key(official$adqsadas), c("USUBJID", "PARAMCD", "AVISITN", "RECORD")
  )
)
for (d in names(results)) {
  r <- results[[d]]
  if (r$records$only_official + r$records$only_derived + r$records$duplicate_keys_derived > 0) {
    stop(d, ": records do not match one to one")
  }
  utils::write.csv(r$diffs, file.path(out_data, "diffs", paste0(tolower(d), "_diffs.csv")), row.names = FALSE)
}

# SAP 15.1 sensitivity: analysed ACTOT per window, default vs strict post-dose rule (efficacy population)
strict <- derive_adqsadas(sdtm, derived$ADSL, post_dose = "retrieval_only")
analysed <- function(x) {
  x %>% filter(PARAMCD == "ACTOT", ANL01FL %in% "Y", EFFFL == "Y") %>% select(USUBJID, AVISIT, AVISITN, AVAL, DTYPE)
}
sensitivity <- full_join(analysed(derived$ADQSADAS), analysed(strict), by = c("USUBJID", "AVISIT", "AVISITN"),
                         suffix = c(".default", ".strict")) %>%
  group_by(AVISITN, AVISIT) %>%
  summarise(
    subjects = n(),
    value_changes = sum(!is.na(AVAL.default) & !is.na(AVAL.strict) & abs(AVAL.default - AVAL.strict) > 1e-9),
    locf_default = sum(DTYPE.default %in% "LOCF"),
    locf_strict = sum(DTYPE.strict %in% "LOCF"),
    .groups = "drop"
  ) %>%
  arrange(AVISITN) %>%
  select(-AVISITN)

explanations <- yaml::read_yaml("config/adam_discrepancies.yaml")
rep <- write_step2_report(results, explanations, sensitivity, "reports/step2_adam_comparison.md")
utils::write.csv(
  rep$variables %>% select(dataset, variable, status, n_compared, n_equal, n_differ, n_missing_one_side, explained_by),
  "reports/step2/variable_comparison.csv", row.names = FALSE, na = ""
)
utils::write.csv(rep$summary, "reports/step2/summary.csv", row.names = FALSE)
utils::write.csv(sensitivity, "reports/step2/sap15_1_sensitivity.csv", row.names = FALSE)
print(as.data.frame(rep$summary))
