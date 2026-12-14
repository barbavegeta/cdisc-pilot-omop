select usubjid, mhseq::integer as mhseq, mhterm, mhdecod, mhcat, mhsev, mhstdtc, mhdtc, trim_scale(round(visitnum::numeric, 2)) as visitnum
from {{ source('sdtm', 'mh') }}
