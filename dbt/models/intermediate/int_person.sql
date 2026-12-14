-- One row per DM subject (306, screen failures included: decision D1), with person and care-site IDs.
with dm as (
    select * from {{ ref('stg_sdtm__dm') }}
),

first_visit as (
    select usubjid, min({{ dtc_date('svstdtc') }}) as first_visit_date
    from {{ ref('stg_sdtm__sv') }}
    group by usubjid
),

sites as (
    select siteid, row_number() over (order by siteid) as care_site_id
    from (select distinct siteid from dm) as s
)

select
    row_number() over (order by dm.usubjid) as person_id,
    dm.*,
    first_visit.first_visit_date,
    {{ dtc_date('dm.rfstdtc') }} as rfstdt,
    sites.care_site_id
from dm
left join first_visit using (usubjid)
left join sites using (siteid)
