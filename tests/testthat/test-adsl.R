test_that("round_sas rounds halves away from zero", {
  expect_equal(round_sas(74.25, 1), 74.3) # R's round() gives 74.2
  expect_equal(round_sas(0.15, 1), 0.2)
  expect_equal(round_sas(-2.5), -3)
  expect_equal(round_sas(c(1.04, NA), 1), c(1.0, NA))
})

test_that("SITEGR1 pools sites with fewer than 3 subjects in any arm", {
  adsl <- tibble(
    SITEID = c(rep("A", 9), rep("B", 4), rep("C", 5)),
    TRT01P = c(rep(c("P", "L", "H"), 3), "P", "L", "H", "H", "P", "L", "H", "P", "L")
  )
  out <- derive_sitegr1(adsl)
  expect_equal(unique(out$SITEGR1[out$SITEID == "A"]), "A")
  # B and C each have an arm with fewer than 3; pooled they have at least 3 per arm
  expect_true(all(out$SITEGR1[out$SITEID %in% c("B", "C")] == "900"))
})

test_that("CUMDOSE uses 54/81/54 mg intervals for the high dose", {
  d <- as.Date(c("2020-01-01", "2020-01-14", "2020-06-01", "2020-07-01"))
  # completed: 14 days at 54, visit4->visit12 at 81, visit12->end at 54
  expect_equal(cumulative_dose(81, d[1], d[4], d[2], d[3]),
               54 * 14 + 81 * as.numeric(d[3] - d[2]) + 54 * as.numeric(d[4] - d[3]))
  # stopped before visit 4
  expect_equal(cumulative_dose(81, d[1], as.Date("2020-01-10"), d[2], d[3]), 54 * 10)
  expect_equal(cumulative_dose(54, d[1], d[4], d[2], d[3]), 54 * as.numeric(d[4] - d[1] + 1))
  expect_equal(cumulative_dose(0, d[1], d[4], d[2], d[3]), 0)
})

test_that("ADSL from the pharmaversesdtm subset follows the define rules", {
  sdtm <- fixture_sdtm()
  adsl <- derive_adsl(sdtm)
  randomised <- sdtm$dm %>% filter(ARMCD != "Scrnfail")

  expect_setequal(adsl$USUBJID, randomised$USUBJID) # screen failures excluded
  expect_false(anyDuplicated(adsl$USUBJID) > 0)

  v3 <- sdtm$sv %>% filter(VISITNUM == 3) %>% transmute(USUBJID, d = as.Date(SVSTDTC))
  chk <- adsl %>% inner_join(v3, by = "USUBJID")
  expect_equal(chk$TRTSDT, chk$d)

  last_ex <- sdtm$ex %>% group_by(USUBJID) %>% slice_max(EXSEQ, n = 1) %>% transmute(USUBJID, e = as.Date(EXENDTC))
  chk <- adsl %>% inner_join(last_ex, by = "USUBJID") %>% filter(!is.na(e))
  expect_equal(chk$TRTEDT, chk$e)
  expect_equal(adsl$TRTDUR, as.numeric(adsl$TRTEDT - adsl$TRTSDT + 1))

  expect_true(all(adsl$ITTFL == "Y"))
  expect_equal(adsl$EFFFL == "Y", adsl$USUBJID %in% sdtm$qs$USUBJID[sdtm$qs$VISITNUM > 3])
  expect_true(all(adsl$MMSETOT == 2 + 4 + 6))
  expect_equal(adsl$TRT01PN, unname(TRT_DOSE[adsl$TRT01P]))
  expect_equal(adsl$AGEGR1, c("<65", "65-80", ">80")[cut(adsl$AGE, c(-Inf, 64, 80, Inf), labels = FALSE)])

  entcrit <- sdtm$suppds$USUBJID[sdtm$suppds$QNAM == "ENTCRIT"]
  expect_true(all(adsl$DCREASCD[adsl$USUBJID %in% entcrit] == "I/E Not Met"))
  expect_equal(adsl$DISCONFL %in% "Y", adsl$DCREASCD != "Completed")
})

test_that("a missing baseline weight leaves BMIBL and BMIBLGR1 missing", {
  sdtm <- fixture_sdtm()
  who <- sort(unique(sdtm$dm$USUBJID[sdtm$dm$ARMCD != "Scrnfail"]))[1]
  sdtm$vs <- sdtm$vs %>% filter(!(USUBJID == who & VSTESTCD == "WEIGHT" & VISITNUM == 3))
  adsl <- derive_adsl(sdtm)
  expect_true(is.na(adsl$BMIBL[adsl$USUBJID == who]))
  expect_true(is.na(adsl$BMIBLGR1[adsl$USUBJID == who]))
  other <- adsl %>% filter(USUBJID != who)
  expect_equal(other$BMIBL, round_sas(other$WEIGHTBL / (other$HEIGHTBL / 100)^2, 1))
})
