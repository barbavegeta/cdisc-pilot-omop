select usubjid, seseq::integer as seseq, etcd, element, sestdtc, seendtc
from {{ source('sdtm', 'se') }}
