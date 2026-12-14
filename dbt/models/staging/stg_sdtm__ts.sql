select tsseq::integer as tsseq, tsparmcd, tsparm, tsval
from {{ source('sdtm', 'ts') }}
