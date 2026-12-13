# Record-by-record, variable-by-variable comparison of a re-derived ADaM dataset with the official one.

as_comparable <- function(x) {
  if (inherits(x, "Date")) return(as.numeric(x))
  if (inherits(x, "POSIXt")) return(as.numeric(x))
  if (is.character(x)) {
    x <- str_squish(x)
    x[x == ""] <- NA_character_
    return(x)
  }
  as.vector(x)
}

values_equal <- function(a, b, tol) {
  both_na <- is.na(a) & is.na(b)
  one_na <- xor(is.na(a), is.na(b))
  if (is.numeric(a) && is.numeric(b)) {
    same <- !is.na(a) & !is.na(b) & abs(a - b) <= tol
  } else {
    same <- !is.na(a) & !is.na(b) & as.character(a) == as.character(b)
  }
  list(equal = both_na | same, one_na = one_na)
}

#' Compare `ours` with `official` matched on `keys`.
#' Returns list(records = one-row summary, variables = per-variable summary, diffs = differing values).
compare_adam <- function(ours, official, keys, tol = 1e-6, max_examples = 3) {
  stopifnot(all(keys %in% names(ours)), all(keys %in% names(official)))
  dup <- function(d) sum(duplicated(as.data.frame(d)[keys]))
  o <- ours %>% mutate(across(everything(), as_comparable), .in_ours = TRUE)
  f <- official %>% mutate(across(everything(), as_comparable), .in_off = TRUE)
  j <- full_join(o, f, by = keys, suffix = c(".ours", ".off"), relationship = "one-to-one")
  m <- j %>% filter(.in_ours %in% TRUE, .in_off %in% TRUE)
  records <- tibble(
    official_records = nrow(official), derived_records = nrow(ours), matched = nrow(m),
    only_official = sum(is.na(j$.in_ours)), only_derived = sum(is.na(j$.in_off)),
    duplicate_keys_official = dup(official), duplicate_keys_derived = dup(ours)
  )
  value_vars <- setdiff(names(official), keys)
  var_rows <- list()
  diffs <- list()
  for (v in value_vars) {
    if (!v %in% names(ours)) {
      var_rows[[v]] <- tibble(variable = v, status = "not derived", n_compared = nrow(m), n_equal = NA_integer_,
                              n_differ = NA_integer_, n_missing_one_side = NA_integer_, examples = NA_character_)
      next
    }
    a <- m[[paste0(v, ".ours")]]
    b <- m[[paste0(v, ".off")]]
    if (is.numeric(a) != is.numeric(b)) {
      a <- as.character(a)
      b <- as.character(b)
    }
    eq <- values_equal(a, b, tol)
    bad <- which(!eq$equal)
    ex <- if (length(bad)) {
      paste(utils::head(unique(paste0(format(a[bad]), " vs ", format(b[bad]))), max_examples), collapse = "; ")
    } else {
      NA_character_
    }
    var_rows[[v]] <- tibble(
      variable = v, status = if (length(bad)) "differs" else "identical", n_compared = nrow(m),
      n_equal = sum(eq$equal), n_differ = length(bad), n_missing_one_side = sum(eq$one_na[bad]),
      examples = ex
    )
    if (length(bad)) {
      diffs[[v]] <- m[bad, keys, drop = FALSE] %>%
        mutate(variable = v, derived = as.character(a[bad]), official = as.character(b[bad]))
    }
  }
  list(
    records = records,
    variables = bind_rows(var_rows),
    diffs = bind_rows(diffs),
    unmatched = bind_rows(
      j %>% filter(is.na(.in_ours)) %>% select(all_of(keys)) %>% mutate(side = "official only"),
      j %>% filter(is.na(.in_off)) %>% select(all_of(keys)) %>% mutate(side = "derived only")
    )
  )
}
