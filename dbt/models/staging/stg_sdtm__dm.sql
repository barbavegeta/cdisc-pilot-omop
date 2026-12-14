select
    usubjid, subjid, siteid, country, age::integer as age, ageu, sex, race, ethnic,
    armcd, arm, actarmcd, actarm, rfstdtc, rfendtc, rfxstdtc, rfxendtc, rfpendtc, dthdtc, dthfl, studyid
from {{ source('sdtm', 'dm') }}
