select
    usubjid, exseq::integer as exseq, extrt, exdose, exdosu, exdosfrm, exdosfrq, exroute, exstdtc, exendtc,
    trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'ex') }}
