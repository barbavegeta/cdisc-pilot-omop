-- death <- DM, AE (3.8).
{{ cdm_project('death', ref('int_death'), [
    'person_id', 'death_date', 'death_type_concept_id', 'cause_concept_id', 'cause_source_value'
]) }}
