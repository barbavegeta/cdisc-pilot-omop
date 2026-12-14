select
    usubjid, cmseq::integer as cmseq, cmtrt, cmdecod, cmindc, cmclas, cmdose, cmdosu, cmdosfrq, cmroute,
    cmstdtc, cmendtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'cm') }}
