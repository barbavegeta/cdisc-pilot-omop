select
    usubjid, lbseq::integer as lbseq, lbtestcd, lbtest, lbcat, lborres, lborresu, lbstresc, lbstresn,
    lbstresu, lbstnrlo, lbstnrhi, lbdtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'lb') }}
