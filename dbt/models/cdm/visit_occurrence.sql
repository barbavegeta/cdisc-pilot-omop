-- visit_occurrence <- SV (3.5).
with final as (
    select
        v.visit_occurrence_id,
        v.person_id,
        v.visit_concept_id,
        v.visit_start_date,
        v.visit_end_date,
        32809 as visit_type_concept_id,
        v.care_site_id,
        v.visit as visit_source_value,
        coalesce(c.concept_id, 0) as visit_source_concept_id,
        lag(v.visit_occurrence_id) over (
            partition by v.person_id order by v.visit_start_date, v.visitnum, v.visit_occurrence_id
        ) as preceding_visit_occurrence_id
    from {{ ref('int_visit') }} as v
    left join {{ ref('int_custom_concepts') }} as c
        on c.concept_class_id = 'Planned Visit' and c.concept_code = v.visitnum::text
)

{{ cdm_project('visit_occurrence', 'final', [
    'visit_occurrence_id', 'person_id', 'visit_concept_id', 'visit_start_date', 'visit_end_date',
    'visit_type_concept_id', 'care_site_id', 'visit_source_value', 'visit_source_concept_id',
    'preceding_visit_occurrence_id'
]) }}
