select vocabulary_id, vocabulary_name, vocabulary_reference, vocabulary_version, vocabulary_concept_id
from {{ source('vocab', 'vocabulary') }}
union all
select
    'CDISCPILOT01',
    'CDISC Pilot 01 custom concepts (cdisc-pilot-omop)',
    'https://github.com/barbavegeta/cdisc-pilot-omop',
    'step 3 specification',
    0
