-- cohort_definition <- SUPPDM populations and DM planned arms (3.22).
with final as (
    select cohort_definition_id, cohort_definition_name, cohort_definition_description,
           32880 as definition_type_concept_id, 1147314 as subject_concept_id
    from {{ ref('int_cohort_definition') }}
)

{{ cdm_project('cohort_definition', 'final', [
    'cohort_definition_id', 'cohort_definition_name', 'cohort_definition_description',
    'definition_type_concept_id', 'subject_concept_id'
]) }}
