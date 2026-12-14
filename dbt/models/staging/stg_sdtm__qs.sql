select
    usubjid, qsseq::integer as qsseq, qscat, qsscat, qstestcd, qstest, qsorres, qsstresn, qsstresu, qsdrvfl,
    qsdtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'qs') }}
