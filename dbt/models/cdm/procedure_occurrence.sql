-- procedure_occurrence <- AE terms in the Procedure domain (C5).
{{ cdm_project('procedure_occurrence', ref('int_procedure_occurrence'), [
    'procedure_occurrence_id', 'person_id', 'procedure_concept_id', 'procedure_date', 'procedure_end_date',
    'procedure_type_concept_id', 'procedure_source_value', 'procedure_source_concept_id'
]) }}
