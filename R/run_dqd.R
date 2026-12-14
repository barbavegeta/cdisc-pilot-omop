# Step 4: run the OHDSI DataQualityDashboard on the OMOP CDM built by dbt (schema cdm; vocabulary tables in cdm,
# results tables in results). Connection from the libpq variables in .env. Writes:
#   data/derived/dqd/dqd_results.json   full DQD output (aggregate counts; viewable with DataQualityDashboard::viewDqDashboard);
#                                       `cdisc-omop build-report` summarises it into reports/step4/dqd_checks.csv
# DQD 2.9.1 with DatabaseConnector 8.0.0 fails while closing its connection after writeToTable, so results are
# not written to a database table.
# Usage: Rscript R/run_dqd.R [numThreads]

suppressPackageStartupMessages({
  library(DatabaseConnector)
  library(DataQualityDashboard)
})

args <- commandArgs(trailingOnly = TRUE)
num_threads <- if (length(args) >= 1) as.integer(args[[1]]) else 1L

if (file.exists(".env")) readRenviron(".env")
env <- function(name) {
  v <- Sys.getenv(name)
  if (!nzchar(v)) stop("environment variable ", name, " is not set (see .env.example)")
  v
}

jar_folder <- normalizePath(file.path("data", "jdbc"), mustWork = FALSE)
if (!length(list.files(jar_folder, pattern = "^postgresql.*\\.jar$"))) {
  dir.create(jar_folder, recursive = TRUE, showWarnings = FALSE)
  downloadJdbcDrivers("postgresql", pathToDriver = jar_folder)
}

# do.call passes evaluated values: DQD's worker threads cannot evaluate expressions from this session.
cd <- do.call(createConnectionDetails, list(
  dbms = "postgresql",
  server = paste0(env("PGHOST"), "/", env("PGDATABASE")),
  port = env("PGPORT"),
  user = env("PGUSER"),
  password = env("PGPASSWORD"),
  pathToDriver = jar_folder
))

out_dir <- file.path("data", "derived", "dqd")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

# Vocabulary tables are excluded (DQD's default): they come from Athena, not from this ETL.
res <- executeDqChecks(
  connectionDetails = cd,
  cdmDatabaseSchema = "cdm",
  resultsDatabaseSchema = "results",
  vocabDatabaseSchema = "cdm",
  cohortDatabaseSchema = "results",
  cdmSourceName = "CDISCPILOT01",
  cdmVersion = "5.4",
  numThreads = num_threads,
  outputFolder = out_dir,
  outputFile = "dqd_results.json",
  writeToTable = FALSE,
  checkLevels = c("TABLE", "FIELD", "CONCEPT"),
  tablesToExclude = c("CONCEPT", "VOCABULARY", "CONCEPT_ANCESTOR", "CONCEPT_RELATIONSHIP", "CONCEPT_CLASS",
                      "CONCEPT_SYNONYM", "RELATIONSHIP", "DOMAIN"),
  verboseMode = FALSE
)

o <- res$Overview
cat(sprintf("DQD: %s checks executed, %s passed, %s failed, %s not applicable, %s errors\n",
            o$countTotal, o$countPassed, o$countOverallFailed, o$countTotalNotApplicable, o$countErrorFailed))
