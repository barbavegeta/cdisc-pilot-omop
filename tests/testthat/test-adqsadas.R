trtsdt <- "2020-01-01"

adas_case <- function(trtedt = "2020-12-31") {
  # day 1 baseline; days 60 and 83 both in the Week 8 window (target 56); nothing in Week 16 (85-140);
  # day 170 in Week 24
  qs <- bind_rows(
    fixture_adas("S1", trtsdt, c(1, 60, 83, 170), c(20, 22, 30, 25), c(3, 8, 9, 12)),
    fixture_adas("S1", trtsdt, c(1, 60, 83, 170), c(5, 6, 0, 7), c(3, 8, 9, 12), testcd = "ACITM01")
  ) %>%
    mutate(QSSEQ = row_number())
  list(sdtm = list(qs = qs), adsl = fixture_adsl("S1", trtsdt, trtedt))
}

test_that("windows follow SAP 8.2 on the ADY scale", {
  w <- assign_window(tibble(ADY = c(-2, 1, 2, 84, 85, 140, 141, 300, NA)))
  expect_equal(w$AVISIT, c("Baseline", "Baseline", "Week 8", "Week 8", "Week 16", "Week 16", "Week 24", "Week 24", NA))
  expect_equal(w$AWTDIFF[3], 54)
})

test_that("the analysed record is the closest to target; unselected records keep their observed value", {
  x <- adas_case()
  out <- derive_adqsadas(x$sdtm, x$adsl) %>% filter(PARAMCD == "ACTOT")
  wk8 <- out %>% filter(AVISIT == "Week 8")
  expect_equal(wk8$ADY, c(60, 83))
  expect_equal(wk8$ANL01FL, c("Y", NA))
  expect_equal(wk8$AVAL, c(22, 30)) # the official pilot data overwrite the 30 with the carried 22
  expect_true(all(is.na(wk8$DTYPE)))
  expect_equal(out$CHG, out$AVAL - 20 + ifelse(out$ABLFL %in% "Y", NA, 0))
})

test_that("LOCF fills empty windows from the analysed record only, for ACTOT only", {
  x <- adas_case()
  out <- derive_adqsadas(x$sdtm, x$adsl)
  locf <- out %>% filter(DTYPE %in% "LOCF")
  expect_equal(nrow(locf), 1)
  expect_equal(locf$PARAMCD, "ACTOT")
  expect_equal(locf$AVISIT, "Week 16")
  expect_equal(locf$AVAL, 22)
  # the carried record's identifiers are those of the analysed day-60 record, not the later day-83 one
  expect_equal(locf$ADY, 60)
  expect_equal(locf$QSSEQ, 2)
  expect_equal(locf$AWTDIFF, 112 - 60)
  expect_equal(locf$ANL01FL, "Y")
  expect_equal(locf$CHG, 2)
  # every subject has one analysed ACTOT per window
  anl <- out %>% filter(PARAMCD == "ACTOT", ANL01FL == "Y")
  expect_equal(sort(anl$AVISITN), c(0, 8, 16, 24))
})

test_that("ties go to the earlier assessment", {
  qs <- fixture_adas("S2", trtsdt, c(1, 54, 58), c(10, 11, 12), c(3, 7, 8)) %>% mutate(QSSEQ = row_number())
  out <- derive_adqsadas(list(qs = qs), fixture_adsl("S2", trtsdt, "2020-12-31"))
  expect_equal(out$AVAL[out$AVISIT == "Week 8" & out$ANL01FL %in% "Y"], 11)
})

test_that("SAP 15.1 strict reading drops post-dose assessments outside visit 201", {
  x <- adas_case(trtedt = "2020-05-01") # day 170 is after the last dose, at visit 12
  wk24 <- function(post_dose) {
    derive_adqsadas(x$sdtm, x$adsl, post_dose) %>% filter(PARAMCD == "ACTOT", AVISIT == "Week 24", ANL01FL %in% "Y")
  }
  expect_equal(wk24("keep")$AVAL, 25)
  expect_equal(wk24("retrieval_only")$AVAL, 22)
  expect_equal(wk24("retrieval_only")$DTYPE, "LOCF")
  x$sdtm$qs$VISITNUM[x$sdtm$qs$VISITNUM == 12] <- 201
  expect_equal(wk24("retrieval_only")$AVAL, 25)
})

test_that("the comparison key separates carried-forward and observed records", {
  d <- tibble(QSSEQ = c(1, 2, 2), DTYPE = c(NA, "LOCF", "LOCF"), ANL01FL = c("Y", "Y", NA))
  expect_equal(adqsadas_key(d)$RECORD, c("1", "LOCF", "2"))
})
