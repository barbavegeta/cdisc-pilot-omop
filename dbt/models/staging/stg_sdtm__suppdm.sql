select usubjid, qnam, qlabel, qval
from {{ source('sdtm', 'suppdm') }}
