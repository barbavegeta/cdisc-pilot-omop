select usubjid, scseq::integer as scseq, sctestcd, sctest, scorres, scstresn, scdtc
from {{ source('sdtm', 'sc') }}
