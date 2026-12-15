-- Every record mapped by text keeps the text it was mapped from.
select 'condition_occurrence' as omop_table, condition_occurrence_id::bigint as id
from {{ ref('condition_occurrence') }} where coalesce(condition_source_value, '') = ''
union all
select 'procedure_occurrence', procedure_occurrence_id
from {{ ref('procedure_occurrence') }} where coalesce(procedure_source_value, '') = ''
union all
select 'observation', observation_id
from {{ ref('observation') }} where observation_concept_id = 43054928 and coalesce(observation_source_value, '') = ''
union all
select 'drug_exposure', drug_exposure_id
from {{ ref('drug_exposure') }} where coalesce(drug_source_value, '') = ''
union all
select 'measurement', measurement_id
from {{ ref('measurement') }} where coalesce(measurement_source_value, '') = ''
