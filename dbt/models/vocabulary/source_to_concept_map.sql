{{ config(materialized='table') }}
-- Not used: source-to-concept maps live in the dbt seeds (crosswalk_*), which keep method and review notes.
{{ cdm_empty('source_to_concept_map') }}
