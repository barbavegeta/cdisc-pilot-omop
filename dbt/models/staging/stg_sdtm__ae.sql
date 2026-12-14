select
    usubjid, aeseq::integer as aeseq, aeterm, aedecod, aeptcd, aebodsys, aesoc,
    aesev, aeser, aerel, aeout, aescan, aescong, aesdisab, aesdth, aeshosp, aeslife, aesod,
    aestdtc, aeendtc
from {{ source('sdtm', 'ae') }}
