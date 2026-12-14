-- drug_exposure <- EX, CM (3.11, 3.12).
{{ cdm_project('drug_exposure', ref('int_drug_exposure'), [
    'drug_exposure_id', 'person_id', 'drug_concept_id', 'drug_exposure_start_date', 'drug_exposure_end_date',
    'verbatim_end_date', 'drug_type_concept_id', 'quantity', 'days_supply', 'sig', 'route_concept_id',
    'visit_occurrence_id', 'drug_source_value', 'drug_source_concept_id', 'route_source_value',
    'dose_unit_source_value'
]) }}
