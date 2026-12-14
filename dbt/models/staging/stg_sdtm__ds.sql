select usubjid, dsseq::integer as dsseq, dsterm, dsdecod, dscat, dsstdtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'ds') }}
