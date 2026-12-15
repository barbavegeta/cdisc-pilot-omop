-- condition_era <- condition_occurrence: OHDSI era logic, 30-day gap (C8).
with spans as (
    select person_id, condition_concept_id, condition_start_date as start_date,
           coalesce(condition_end_date, condition_start_date + 1) as end_date, 1 as n, 0 as days
    from {{ ref('condition_occurrence') }}
    where condition_concept_id <> 0
),

eras as (
    {{ collapse_eras('spans', 'person_id, condition_concept_id', 30) }}
),

final as (
    select
        row_number() over (order by person_id, condition_concept_id, start_date) as condition_era_id,
        person_id, condition_concept_id, start_date as condition_era_start_date, end_date as condition_era_end_date,
        n as condition_occurrence_count
    from eras
)

{{ cdm_project('condition_era', 'final', [
    'condition_era_id', 'person_id', 'condition_concept_id', 'condition_era_start_date', 'condition_era_end_date',
    'condition_occurrence_count'
]) }}
