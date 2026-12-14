select
    usubjid, vsseq::integer as vsseq, vstestcd, vstest, vspos, vsloc, vsorres, vsorresu, vsstresn, vsstresu,
    vsstat, vsdtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'vs') }}
