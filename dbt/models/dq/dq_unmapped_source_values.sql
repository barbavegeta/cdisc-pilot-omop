-- Source values left on concept 0, with their record counts: the work list for the reviewed crosswalks (C5).
select 'condition_occurrence' as omop_table, 'AE' as sdtm_source, condition_source_value as source_value, count(*) as records
from {{ ref('condition_occurrence') }} where condition_concept_id = 0 group by 3
union all
select 'observation', 'MH', observation_source_value, count(*)
from {{ ref('observation') }} where observation_concept_id = 43054928 and value_as_concept_id = 0 group by 3
union all
select 'drug_exposure', l.sdtm_domain, d.drug_source_value, count(*)
from {{ ref('drug_exposure') }} as d
inner join {{ ref('record_lineage') }} as l on l.omop_table = 'drug_exposure' and l.omop_id = d.drug_exposure_id
where d.drug_concept_id = 0 group by 2, 3
union all
select 'measurement', l.sdtm_domain, m.measurement_source_value, count(*)
from {{ ref('measurement') }} as m
inner join {{ ref('record_lineage') }} as l on l.omop_table = 'measurement' and l.omop_id = m.measurement_id
where m.measurement_concept_id = 0 group by 2, 3
