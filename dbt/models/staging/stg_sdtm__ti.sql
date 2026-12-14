select ietestcd, ietest, iecat
from {{ source('sdtm', 'ti') }}
