select concept_id, concept_synonym_name, language_concept_id from {{ source('vocab', 'concept_synonym') }}
