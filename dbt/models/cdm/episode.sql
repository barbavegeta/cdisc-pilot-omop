-- episode <- SE treatment elements (3.20).
{{ cdm_project('episode', ref('int_episode'), [
    'episode_id', 'person_id', 'episode_concept_id', 'episode_start_date', 'episode_end_date', 'episode_number',
    'episode_object_concept_id', 'episode_type_concept_id', 'episode_source_value', 'episode_source_concept_id'
]) }}
