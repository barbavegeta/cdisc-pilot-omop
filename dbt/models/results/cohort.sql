-- cohort <- SUPPDM (QVAL = Y) and DM planned arms (3.23); from first dose to the end of the observation period.
with members as (
    select s.usubjid, s.qnam as code from {{ ref('stg_sdtm__suppdm') }} as s where s.qval = 'Y'
    union all
    select usubjid, armcd from {{ ref('stg_sdtm__dm') }} where armcd <> 'Scrnfail'
),

final as (
    select
        d.cohort_definition_id,
        p.person_id as subject_id,
        p.rfstdt as cohort_start_date,
        op.observation_period_end_date as cohort_end_date
    from members as m
    inner join {{ ref('int_cohort_definition') }} as d using (code)
    inner join {{ ref('int_person') }} as p using (usubjid)
    inner join {{ ref('int_observation_period') }} as op using (person_id)
)

{{ cdm_project('cohort', 'final', ['cohort_definition_id', 'subject_id', 'cohort_start_date', 'cohort_end_date']) }}
