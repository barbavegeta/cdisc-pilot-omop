-- Convention C7: one period per person, from the earliest date recorded at a study visit (SV, LB, VS, QS, SC,
-- EX, DS) to the later of DM.RFPENDTC and the last dated study record (SV, EX, DS, LB, VS, QS, AE end), death
-- included. AE, CM and MH start dates describe history before the study and do not open the period.
with dated as (
    select usubjid, {{ dtc_date('svstdtc') }} as d from {{ ref('stg_sdtm__sv') }}
    union all select usubjid, {{ dtc_date('svendtc') }} from {{ ref('stg_sdtm__sv') }}
    union all select usubjid, {{ dtc_date('exstdtc') }} from {{ ref('stg_sdtm__ex') }}
    union all select usubjid, {{ dtc_date('exendtc') }} from {{ ref('stg_sdtm__ex') }}
    union all select usubjid, {{ dtc_date('dsstdtc') }} from {{ ref('stg_sdtm__ds') }}
    union all select usubjid, {{ dtc_date('lbdtc') }} from {{ ref('stg_sdtm__lb') }}
    union all select usubjid, {{ dtc_date('vsdtc') }} from {{ ref('stg_sdtm__vs') }}
    union all select usubjid, {{ dtc_date('qsdtc') }} from {{ ref('stg_sdtm__qs') }}
    union all select usubjid, {{ dtc_end('aeendtc') }} from {{ ref('stg_sdtm__ae') }}
    union all select usubjid, {{ dtc_end('dthdtc') }} from {{ ref('stg_sdtm__dm') }}
    union all select usubjid, {{ dtc_date('rfpendtc') }} from {{ ref('stg_sdtm__dm') }}
),

visit_dated as (
    select usubjid, {{ dtc_date('svstdtc') }} as d from {{ ref('stg_sdtm__sv') }}
    union all select usubjid, {{ dtc_date('lbdtc') }} from {{ ref('stg_sdtm__lb') }}
    union all select usubjid, {{ dtc_date('vsdtc') }} from {{ ref('stg_sdtm__vs') }}
    union all select usubjid, {{ dtc_date('qsdtc') }} from {{ ref('stg_sdtm__qs') }}
    union all select usubjid, {{ dtc_date('scdtc') }} from {{ ref('stg_sdtm__sc') }}
    union all select usubjid, {{ dtc_date('exstdtc') }} from {{ ref('stg_sdtm__ex') }}
    union all select usubjid, {{ dtc_date('dsstdtc') }} from {{ ref('stg_sdtm__ds') }}
),

first_dates as (
    select usubjid, min(d) as first_date from visit_dated group by usubjid
),

last_dates as (
    select usubjid, max(d) as last_date from dated group by usubjid
)

select
    p.person_id as observation_period_id,
    p.person_id,
    p.usubjid,
    f.first_date as observation_period_start_date,
    l.last_date as observation_period_end_date,
    32809 as period_type_concept_id
from {{ ref('int_person') }} as p
inner join first_dates as f using (usubjid)
inner join last_dates as l using (usubjid)
