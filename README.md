# From CDISC SDTM and ADaM to the OMOP CDM: what a clinical trial loses on the way

[![CI](https://github.com/barbavegeta/cdisc-pilot-omop/actions/workflows/ci.yml/badge.svg)](https://github.com/barbavegeta/cdisc-pilot-omop/actions/workflows/ci.yml)

A case study on the public CDISC Pilot 01 trial (CDISCPILOT01), which compared a xanomeline skin patch with
placebo in people with mild to moderate Alzheimer's disease.

## The question

Clinical trials are submitted to regulators such as the FDA in CDISC standards. SDTM holds the records as
collected, and ADaM holds the datasets behind the statistical analysis. The OMOP Common Data Model was designed
for observational health data, so moving a trial into it changes the structure and the coding of every record.
Which information survives the move, and can the trial's own results still be reproduced from the OMOP version?

This project re-derives three of the pilot's ADaM datasets from SDTM, builds an OMOP CDM v5.4 database from
the same SDTM files and runs two of the trial's analyses on both sides.

**The short answer.** Almost every record survives, and the analysis rules do not. A query written from the
OMOP tables alone gives a mean ADAS-Cog (11) change at week 24 of -0.01 in the low-dose arm, where the ADaM
gives 2.00. When the ADaM rules are applied to the OMOP data, both analyses match the ADaM in every arm. Of
the 313 SDTM variables, 106 have no home in the CDM.

## Sources and attribution

The SDTM and ADaM datasets, their define.xml files and the study documents come from the
[CDISC SDTM/ADaM Pilot Project](https://github.com/cdisc-org/sdtm-adam-pilot-project), © Clinical Data
Interchange Standards Consortium (CDISC), and are used under the Terms of Use in that repository. Those terms
require attribution to CDISC and forbid redistribution for a fee. No dataset is stored here:
`cdisc-omop fetch` downloads the files at commit `667511d4b183` and checks each one against its size and git
hash. The reports in this repository hold aggregate counts only.

The OMOP vocabularies are release v5.0 29-AUG-26 from [OHDSI Athena](https://athena.ohdsi.org), downloaded
with a free account and not redistributed. The MedDRA and WHODrug terms that appear in the crosswalk files
were read from the public pilot data; no MedDRA or WHODrug release was used.

Continuous integration runs on a small subset of
[pharmaversesdtm](https://github.com/pharmaverse/pharmaversesdtm) (Apache 2.0) and on hand-written fixtures.

## Inventory

| Standard | Datasets | Records | Metadata |
|---|---|---|---|
| SDTM 3.1.2 | 22 | 294,677 | define.xml 1.0.0 |
| ADaM 2.1 | 10 | 212,321 | define.xml 1.0.0 with draft analysis results metadata |

DM holds 306 subjects. 52 of them failed screening and 254 were randomised: 86 to placebo, 84 to low dose and
84 to high dose. For 12 subjects randomised to high dose, SDTM gives low dose as the actual arm. EPOCH appears
only in the trial design dataset TA, so the epoch of a subject's record has to be inferred from dates.

The efficacy endpoints are stored differently on each side:

| Endpoint | Role | SDTM (QS) | ADaM |
|---|---|---|---|
| ADAS-Cog (11) | primary | `ACTOT`, 818 records | `ADQSADAS`, `PARAMCD` = `ACTOT`, 1,040 records of which 241 labelled LOCF (last observation carried forward) |
| CIBIC+ | primary | `CIBIC`, 562 records | `ADQSCIBC`, `PARAMCD` = `CIBICVAL`, 730 records of which 168 labelled LOCF |
| NPI-X | secondary | `NPTOT`, 2,360 records | `ADQSNPIX`, `PARAMCD` = `NPTOTMN`, 468 averaged records |

Adverse events and medical history are coded in MedDRA 8.0, concomitant medications in WHODrug 200604. In the
public files every MedDRA code variable is empty and the two middle levels of the hierarchy (HLT and HLGT) are
masked, which leaves term text as the only key for mapping.

Parsing define.xml also exposed errors in the metadata. Its selection rule for the primary ADAS-Cog table, for
instance, asks for `PARAMCD` = `ATOT`, a code that `ADQSADAS` does not contain. The full list is in the
[inventory report](reports/step1_inventory.md).

## ADaM re-derivation

ADSL, ADAE and ADQSADAS were re-derived from SDTM with the R package
[admiral](https://pharmaverse.github.io/admiral/) and compared with the official datasets value by value. All
records matched on their keys.

| Dataset | Records | Variables compared | Identical | Values compared | Values differing |
|---|---|---|---|---|---|
| ADSL | 254 | 47 | 46 | 11,938 | 1 |
| ADAE | 1,191 | 53 | 51 | 63,123 | 8 |
| ADQSADAS | 12,463 | 37 | 27 | 461,131 | 274 |

The differences have four causes. In each of them the official dataset departs from its own written
specification:

| Dataset | Records | Cause |
|---|---|---|
| ADSL | 1 | A subject with no baseline weight is still placed in the BMI group `<25`. |
| ADAE | 4 | Duration is missing for events whose start day was imputed, because the program computes it before the imputation. |
| ADQSADAS | 19 | An observed score in a record outside the analysis is overwritten by the carried-forward value and labelled LOCF. |
| ADQSADAS | 33 | A carried-forward record has the right value and points to a different source visit. |

None of these changes the primary analysis. One reading of the statistical analysis plan (SAP) would: section
15.1 admits assessments made after the last dose only when they come from the retrieval visit, and the official
dataset does not enforce it. Applied strictly, the rule changes the week 24 value of 45 of the 234 efficacy
subjects. The [comparison report](reports/step2_adam_comparison.md) covers this sensitivity analysis and the
rules that define.xml states loosely or wrongly.

## Mapping specification

The mapping is a machine-readable file, [`config/omop_mapping.yaml`](config/omop_mapping.yaml). A validator
checks it against the CDM v5.4 field list and against the SDTM variables, so that none is left without a
decision. The [specification report](reports/step3_mapping_specification.md) has the field-level rules.

| SDTM | OMOP | Approach |
|---|---|---|
| DM | person, observation_period, death, observation | Screen failures are kept as persons. Planned and actual arm are observations. |
| SV | visit_occurrence | The protocol visit survives as a custom source concept. |
| AE | condition_occurrence, observation, procedure_occurrence, measurement | The domain of the standard concept decides the table. Severity, seriousness, causality and outcome are linked observations. |
| MH | observation | "Medical history" with the SNOMED condition as value, following the CDM convention. |
| EX, CM | drug_exposure | RxNorm. A medication with no recorded stop date runs to the end of the observation period. |
| LB, VS | measurement | LOINC, with UCUM units. |
| QS | measurement | Only the ADAS-Cog (11) total has a standard concept. The other 135 test codes keep custom source concepts. |
| DS, SC, SUPPDS | observation | Disposition, years of education and one entry-criteria flag. |
| SE | episode | Treatment elements only, linked to their exposures. |
| SUPPDM | cohort, cohort_definition | One cohort for each analysis population; the planned arms, from DM, are cohorts as well. |
| RELREC | fact_relationship | Links between adverse events and disposition events. |
| TS, TI | cdm_source, metadata | Trial summary and eligibility criteria. |

Some of what makes a trial a trial has no field in the CDM. This is where it goes:

| Information | Handling |
|---|---|
| Arms and randomisation | Observations and cohorts. SDTM itself has no randomisation date. |
| Epochs and trial elements | Episodes for the treatment elements; screening and follow-up are lost. |
| Planned visit schedule | The visit number is kept as a custom concept; the planned day is lost. |
| Study day (`--DY`) | Not stored. It can be recomputed from the first dose, provided the "no day 0" convention is known. |
| Baseline and analysis flags | Lost. They can be derived again only with the written rule. |
| Analysis populations | Cohorts, with the rule as the description. |
| Imputed dates and their flags | OMOP requires full dates and has no imputation flag. A lineage table outside the CDM keeps every original date string. |
| MedDRA hierarchy | Lost, see [Licensing gaps](#licensing-gaps). |
| CDISC controlled terminology | Submission values stay as source values, with OMOP's CDISC concepts where a source concept field exists. |
| The investigational product | Xanomeline is an RxNorm ingredient. The patch and its 54 mg and 81 mg doses have no RxNorm product, so they are custom concepts. |

Custom concepts have IDs above 2,000,000,000 and appear only in source concept fields.

## Data quality

dbt builds the database on PostgreSQL. All 61 data tests pass; they cover keys, referential integrity, dates
and the consistency of eras. Rows that start before a person's observation period are kept and reported as
warnings. Most of them are medications begun before the trial (6,013 rows from 201 people).

Every laboratory and vital sign record has a LOINC concept. Adverse events, medical history and medications had
to be matched by their text, because the pilot has no MedDRA or WHODrug codes to join on:

| Terms | Matched by | Terms | Records |
|---|---|---|---|
| Adverse events and medical history to SNOMED | concept name | 213 | 1,535 |
| | synonym | 151 | 743 |
| | term-by-term review | 216 | 617 |
| | term-by-term review, broader concept | 35 | 112 |
| | no concept fits | 1 | 2 |
| Concomitant medications to RxNorm | concept name | 75 | 2,088 |
| | brand or salt name | 126 | 2,375 |
| | term-by-term review | 91 | 2,928 |
| | no concept fits | 12 | 98 |

A standard concept is present for 99.8% of condition_occurrence rows and 98.7% of concomitant medication rows.
For questionnaires the figure is 0.7%, since the total score is the only item mapped.

The OHDSI DataQualityDashboard ran 2,384 checks: 1,239 passed, 12 failed and 1,133 did not apply to this
database. Each failure has a written explanation in [the build report](reports/step4_build.md).

| Cause | Failed checks | What they flag |
|---|---|---|
| Design decisions | 6 | Custom or zero concepts for questionnaire items and adverse event attributes, medical history dates and HbA1c stored as a fraction |
| Licensing | 3 | No source concepts for MedDRA and WHODrug terms |
| Vocabulary files | 2 | A red cell count unit missing from the check's list, and 3,587 DRUG_STRENGTH rows as released |
| Source data | 1 | Few procedures, because the pilot has no procedures dataset |

## Information-loss audit

### Records and variables

"Lost" counts the variables with no home in the CDM. "Redundant" variables repeat something kept elsewhere,
such as a label next to its code.

| Domain | Records | Loaded | Variables | Mapped | Mapped with loss | Redundant | Lost |
|---|---|---|---|---|---|---|---|
| AE | 1,191 | 1,191 | 35 | 13 | 4 | 5 | 13 |
| CM | 7,510 | 7,489 | 21 | 8 | 2 | 6 | 5 |
| DM | 306 | 306 | 25 | 12 | 4 | 5 | 4 |
| DS | 596 | 306 | 13 | 7 | 0 | 5 | 1 |
| EX | 591 | 591 | 17 | 9 | 2 | 3 | 3 |
| LB | 59,580 | 59,580 | 23 | 12 | 0 | 4 | 7 |
| MH | 1,818 | 1,818 | 19 | 6 | 2 | 5 | 6 |
| QS | 121,749 | 121,749 | 20 | 10 | 2 | 4 | 4 |
| SC | 254 | 254 | 14 | 6 | 0 | 5 | 3 |
| SE | 752 | 356 | 9 | 6 | 0 | 2 | 1 |
| SV | 3,559 | 3,558 | 8 | 5 | 0 | 2 | 1 |
| VS | 29,643 | 29,635 | 24 | 10 | 0 | 5 | 9 |

Every record left out follows a rule. The 290 DS records are protocol milestones already present as visits,
and the 396 SE records are screening, follow-up or unplanned elements. The 21 medications have no start date,
which OMOP requires, and the 8 vital signs were not done. The one SV record shares its subject and visit number
with another, and both are loaded as visits.

Over all 22 SDTM datasets, 122 variables are mapped, 19 are mapped with loss, 66 are redundant and 106 are lost.
TA, TE, TV, SUPPAE and SUPPLB lose every variable, and with them go the planned schedule of the trial and the
supplemental analysis flags.

### Analysis 1: subjects with a treatment-emergent adverse event

Safety population. The OMOP query counts condition_occurrence rows that start on or after the first dose, by
actual arm.

| Arm | ADaM | OMOP query | OMOP with the ADaM rules |
|---|---|---|---|
| Placebo | 65/86 (75.6%) | 60/86 (69.8%) | 65/86 (75.6%) |
| Xanomeline low dose | 77/84 (91.7%) | 75/96 (78.1%) | 77/84 (91.7%) |
| Xanomeline high dose | 76/84 (90.5%) | 64/72 (88.9%) | 76/84 (90.5%) |

Two things separate the first two columns.

The first is where OMOP files the events. SNOMED concepts for many complaints belong to the Observation domain,
so 289 of the 1,126 treatment-emergent records are outside condition_occurrence, and 19 subjects have none left
in that table. Of those 289 records, 229 are application site reactions, the events a skin patch is expected to
cause.

The second is the arm. SDTM assigns 12 subjects randomised to high dose to the low-dose arm, because the
54 mg titration dose is all they received. The ADaM keeps them in the arm they were randomised to.

### Analysis 2: ADAS-Cog (11) change from baseline at week 24

Efficacy population. Higher scores mean worse cognition, so a positive change is a decline. The OMOP query
takes the visit labelled WEEK 24 and the last value on or before the first dose.

| Arm | ADaM: n | Mean change | OMOP query: n | Mean change | OMOP with the SAP rules: n | Mean change |
|---|---|---|---|---|---|---|
| Placebo | 79 | 2.54 | 59 | 2.06 | 79 | 2.54 |
| Xanomeline low dose | 81 | 2.00 | 27 | -0.01 | 81 | 2.00 |
| Xanomeline high dose | 74 | 1.47 | 30 | 1.27 | 74 | 1.47 |

Only 116 of the 234 subjects have a result at the visit labelled WEEK 24. The ADaM fills the gap with two rules
from the SAP. Its week 24 window accepts any assessment after study day 140 and takes the one closest to day
168, which brings in 40 values from other visits. For the 79 subjects with nothing in that window, the last
earlier value is carried forward. The OMOP tables hold every score needed for this and no trace of the rules.

### What a researcher can trust

The OMOP version is reliable for who took part and for what was recorded about them, with dates and values. It
cannot return the trial's pre-specified results unless these rules travel with it:

- the list of tables that hold adverse events
- the arm definition, randomised or received
- the treatment-emergent rule and its date imputation
- the visit windows with their target days
- the baseline definition
- the handling of missing visits

This build carries part of that metadata, as cohorts for the populations and as a lineage table with the
original dates. The adverse event match above reads its dates from that lineage table, which is outside the CDM,
and a researcher who receives only the standard OMOP tables would not have them. The
[audit report](reports/step5_information_loss.md) lists every difference with the number of subjects it affects.

## Licensing gaps

**MedDRA.** Athena releases MedDRA only to licence holders. The free subscriptions are for organisations such as
regulators and non-profit institutions, and no category covers a private individual. Adverse events and medical
history therefore go to SNOMED by term text, their source concepts are 0, and grouping by system organ class is
not possible inside the CDM.

**WHODrug.** OMOP has no WHODrug vocabulary, and subscriptions are sold to organisations. Medications go to
RxNorm by name.

**Questionnaires.** Apart from the ADAS-Cog (11) total, no questionnaire score in the pilot has a fitting standard
concept. SNOMED's Neuropsychiatric Inventory Questionnaire, for example, is a different instrument from the NPI-X
used here. OMOP's CDISC vocabulary lists tests from several of these instruments, but only as non-standard
concepts. This is a gap in content, and no licence would close it.

Evidence for each vocabulary is in [`config/vocabularies.yaml`](config/vocabularies.yaml).

## Limitations

- This is a single pilot study. Its data were prepared to demonstrate the standards, and the package is not a
  full regulatory submission.
- Three of the ten ADaM datasets were re-derived. The audit compares incidences and mean changes; the trial's
  statistical models were not rerun.
- The reviewed term mappings have not been checked by a clinical coder or a licensed MedDRA user.
- The ADAS-Cog (11) total is mapped to the SNOMED concept for the whole Alzheimer's Disease Assessment Scale,
  because there is no standard concept for its 11-item cognitive part.
- Many dates are partial. 5,454 medication records had their start date completed to the earliest possible day,
  which makes some exposures look longer than they were.

## How to run it

You need Docker, [uv](https://docs.astral.sh/uv/), R 4.3.3 and a Java runtime for the DataQualityDashboard. The
project was developed on Ubuntu under WSL2.

```bash
git clone https://github.com/barbavegeta/cdisc-pilot-omop.git && cd cdisc-pilot-omop
cp .env.example .env
uv sync --locked
Rscript -e 'renv::restore()'

# Inventory, ADaM re-derivation and mapping specification
uv run cdisc-omop fetch
uv run cdisc-omop define
uv run cdisc-omop inventory
Rscript R/run_step2.R
uv run cdisc-omop spec
```

For the OMOP build, log in to [Athena](https://athena.ohdsi.org) and download SNOMED, LOINC, RxNorm, RxNorm
Extension, CDISC, Gender, Race and Ethnicity. UCUM and the other small vocabularies are included automatically.
If you make several downloads of the same release, pass all the zip files.

```bash
docker compose up -d db
uv run cdisc-omop load-sdtm
uv run cdisc-omop vocab --zip PATH/TO/ATHENA.zip
uv run cdisc-omop crosswalk
uv run cdisc-omop dbt deps
uv run cdisc-omop dbt build
Rscript R/run_dqd.R 1
uv run cdisc-omop build-report
uv run cdisc-omop audit
```

The tests need neither the CDISC data nor Athena:

```bash
uv run pytest
Rscript -e 'testthat::test_dir("tests/testthat")'
```

GitHub Actions runs both test suites, then builds the whole OMOP database on the fixtures with a stub
vocabulary.

## Skills shown

CDISC SDTM and ADaM, define.xml, ADaM derivation with admiral, clinical trial individual patient data, OMOP CDM
v5.4 mapping specification, OHDSI vocabularies and licensing, dbt, PostgreSQL, OHDSI DataQualityDashboard,
information-loss analysis, R, Python, pytest, testthat, GitHub Actions.
