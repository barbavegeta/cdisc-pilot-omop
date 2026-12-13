official <- tibble(
  ID = c(1, 2, 3), NUM = c(1.5, 2, NA), TXT = c("a", "b ", NA), DT = as.Date(c("2020-01-01", NA, "2020-01-03"))
)

test_that("identical data compare as identical, with tolerance and trimmed text", {
  ours <- official %>% mutate(NUM = NUM + 1e-9, TXT = trimws(TXT))
  cmp <- compare_adam(ours, official, "ID")
  expect_equal(cmp$records$matched, 3)
  expect_true(all(cmp$variables$status == "identical"))
})

test_that("differences, one-sided missing values and unmatched records are counted", {
  ours <- official %>% mutate(NUM = c(1.5, 3, 4), DT = DT + c(0, 0, 1)) %>% filter(ID != 1) %>%
    bind_rows(tibble(ID = 9, NUM = 0, TXT = "z", DT = as.Date("2020-01-01")))
  cmp <- compare_adam(ours, official, "ID")
  expect_equal(cmp$records$only_official, 1)
  expect_equal(cmp$records$only_derived, 1)
  v <- cmp$variables %>% tibble::column_to_rownames("variable")
  expect_equal(v["NUM", "n_differ"], 2)
  expect_equal(v["NUM", "n_missing_one_side"], 1)
  expect_equal(v["DT", "n_differ"], 1)
  expect_equal(v["TXT", "status"], "identical")
  expect_equal(nrow(cmp$diffs), 3)
})

test_that("a variable the derivation lacks is reported, not skipped", {
  cmp <- compare_adam(official %>% select(-TXT), official, "ID")
  expect_equal(cmp$variables$status[cmp$variables$variable == "TXT"], "not derived")
})

test_that("explain_differences fails on an unexplained or recounted difference", {
  vars <- tibble(dataset = "ADSL", variable = c("A", "B"), status = c("identical", "differs"), n_differ = c(0, 2))
  ok <- list(discrepancies = list(list(id = "X", dataset = "ADSL", variables = list("B"), records = 2)))
  expect_equal(explain_differences(vars, ok)$explained_by, c(NA, "X"))
  expect_error(explain_differences(vars, list(discrepancies = list())), "does not match")
  wrong <- ok
  wrong$discrepancies[[1]]$records <- 3
  expect_error(explain_differences(vars, wrong), "does not match")
})
