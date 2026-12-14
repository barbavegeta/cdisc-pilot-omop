select usubjid, trim_scale(round(visitnum::numeric, 2)) as visitnum, visit, visitdy, svstdtc, svendtc
from {{ source('sdtm', 'sv') }}
