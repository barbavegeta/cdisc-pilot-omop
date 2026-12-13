# cdisc-pilot-omop

Clinical trial data from CDISC SDTM and ADaM into the OMOP Common Data Model v5.4, using the public
CDISC Pilot 01 study (CDISCPILOT01: xanomeline vs placebo in mild to moderate Alzheimer's disease), with
an audit of the information each representation keeps and loses.

## Data source and attribution

The SDTM and ADaM datasets, define.xml files and study documents are from the
[CDISC SDTM/ADaM Pilot Project](https://github.com/cdisc-org/sdtm-adam-pilot-project), © Clinical Data
Interchange Standards Consortium (CDISC), used under the CDISC Terms of Use in that repository. The data are
not redistributed here: `cdisc-omop fetch` downloads them from the CDISC repository at a pinned commit and
verifies each file.

## Setup

```bash
uv sync --locked             # Python 3.12 environment from uv.lock
uv run cdisc-omop fetch      # download + verify the CDISC Pilot 01 files into data/raw/
uv run cdisc-omop define     # define.xml -> machine-readable data dictionary (data/derived/define/)
uv run cdisc-omop inventory  # dataset inventory -> reports/step1_inventory.md
uv run pytest
```
