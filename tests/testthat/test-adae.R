test_that("CQ01NAM picks dermatologic events", {
  expect_equal(
    derm_event(
      c("APPLICATION SITE PRURITUS", "ERYTHEMA", "HYPERHIDROSIS", "RASH", "HEADACHE"),
      c("GENERAL DISORDERS", "SKIN AND SUBCUTANEOUS TISSUE DISORDERS", "SKIN AND SUBCUTANEOUS TISSUE DISORDERS",
        "SKIN AND SUBCUTANEOUS TISSUE DISORDERS", "NERVOUS SYSTEM DISORDERS")
    ),
    c(TRUE, TRUE, FALSE, TRUE, FALSE)
  )
})

test_that("ADAE imputes a missing start day, flags treatment-emergent events and first occurrences", {
  sdtm <- fixture_sdtm()
  adsl <- derive_adsl(sdtm)
  subj <- adsl$USUBJID[1]
  # hand-written AEs for one subject, around its TRTSDT
  t0 <- adsl$TRTSDT[1]
  sdtm$ae <- tibble(
    STUDYID = "CDISCPILOT01", USUBJID = subj, AESEQ = 1:4,
    AESTDTC = c(format(t0 - 3), format(t0 + 10), format(t0 + 10), substr(format(t0 + 40), 1, 7)),
    AEENDTC = c(format(t0 - 1), format(t0 + 12), NA, format(t0 + 60)),
    AEDECOD = c("HEADACHE", "ERYTHEMA", "DIZZINESS", "HEADACHE"),
    AEBODSYS = c("NERVOUS SYSTEM DISORDERS", "SKIN AND SUBCUTANEOUS TISSUE DISORDERS",
                 "NERVOUS SYSTEM DISORDERS", "NERVOUS SYSTEM DISORDERS"),
    AESER = c("N", "N", "Y", "N")
  )
  for (v in c("AETERM", "AELLT", "AELLTCD", "AEPTCD", "AEHLT", "AEHLTCD", "AEHLGT", "AEHLGTCD", "AESOC",
              "AESOCCD", "AESEV", "AESCAN", "AESCONG", "AESDISAB", "AESDTH", "AESHOSP", "AESLIFE", "AESOD",
              "AEREL", "AEACN", "AEOUT")) {
    sdtm$ae[[v]] <- NA
  }
  ae <- derive_adae(sdtm, adsl)

  expect_equal(ae$TRTEMFL, c("N", "Y", "Y", "Y"))
  expect_equal(ae$ASTDTF, c(NA, NA, NA, "D"))
  expect_equal(format(ae$ASTDT[4], "%d"), "01")
  expect_equal(ae$ADURN, c(3, 3, NA, as.numeric(ae$AENDT[4] - ae$ASTDT[4] + 1)))
  expect_equal(ae$ASTDY[1], -3)
  # first TEAE: tie on ASTDT broken by AESEQ
  expect_equal(ae$AOCCFL, c(NA, "Y", NA, NA))
  expect_equal(ae$AOCCSFL, c(NA, "Y", "Y", NA))
  expect_equal(ae$AOCCPFL, c(NA, "Y", "Y", "Y"))
  expect_equal(ae$AOCC02FL, c(NA, NA, "Y", NA))
  expect_equal(ae$CQ01NAM, c(NA, "DERMATOLOGIC EVENTS", NA, NA))
  expect_equal(ae$AOCC01FL, c(NA, "Y", NA, NA))
})

test_that("ADAE on the pharmaversesdtm subset keeps one record per AE", {
  sdtm <- fixture_sdtm()
  adsl <- derive_adsl(sdtm)
  ae <- derive_adae(sdtm, adsl)
  expected <- sdtm$ae %>% filter(USUBJID %in% adsl$USUBJID)
  expect_equal(nrow(ae), nrow(expected))
  expect_false(anyDuplicated(ae[c("USUBJID", "AESEQ")]) > 0)
  expect_true(all(ae$TRTEMFL[!is.na(ae$ASTDT) & ae$ASTDT >= ae$TRTSDT] == "Y"))
  first <- ae %>% filter(AOCCFL == "Y")
  expect_false(anyDuplicated(first$USUBJID) > 0)
})
