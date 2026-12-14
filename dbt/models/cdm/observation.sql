-- observation <- DM, SC, MH, AE, DS, SUPPDS (3.7, 3.9 to 3.11, 3.16 to 3.18).
{{ cdm_project('observation', ref('int_observation'), [
    'observation_id', 'person_id', 'observation_concept_id', 'observation_date', 'observation_type_concept_id',
    'value_as_number', 'value_as_string', 'value_as_concept_id', 'visit_occurrence_id', 'observation_source_value',
    'observation_source_concept_id', 'qualifier_source_value', 'value_source_value', 'observation_event_id',
    'obs_event_field_concept_id'
]) }}
