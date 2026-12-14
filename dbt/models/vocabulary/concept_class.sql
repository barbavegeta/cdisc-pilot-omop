select concept_class_id, concept_class_name, concept_class_concept_id
from {{ source('vocab', 'concept_class') }}
union all
select distinct concept_class_id, 'CDISCPILOT01 ' || concept_class_id, 0
from {{ ref('int_custom_concepts') }}
