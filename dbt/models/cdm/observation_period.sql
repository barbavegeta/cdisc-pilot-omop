-- observation_period <- DM, SV and all dated domains (C7, 3.4).
{{ cdm_project('observation_period', ref('int_observation_period'), [
    'observation_period_id', 'person_id', 'observation_period_start_date', 'observation_period_end_date',
    'period_type_concept_id'
]) }}
