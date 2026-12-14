select usubjid, idvar, idvarval, qnam, qlabel, qval
from {{ source('sdtm', 'suppds') }}
