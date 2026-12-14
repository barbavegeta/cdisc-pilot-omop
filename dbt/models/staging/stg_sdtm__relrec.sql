select usubjid, rdomain, idvar, idvarval, relid
from {{ source('sdtm', 'relrec') }}
