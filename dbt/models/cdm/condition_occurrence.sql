-- condition_occurrence <- AE (3.6).
{{ cdm_project('condition_occurrence', ref('int_condition_occurrence'), [
    'condition_occurrence_id', 'person_id', 'condition_concept_id', 'condition_start_date', 'condition_end_date',
    'condition_type_concept_id', 'condition_source_value', 'condition_source_concept_id'
]) }}
