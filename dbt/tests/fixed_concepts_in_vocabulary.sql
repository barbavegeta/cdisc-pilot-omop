-- Every fixed concept of the specification is in the loaded vocabulary, valid, with the listed vocabulary,
-- code, domain and standard flag (Athena download or stub).
select f.concept_id, f.concept_name,
       case
           when c.concept_id is null then 'missing'
           when c.invalid_reason is not null then 'invalid'
           when c.vocabulary_id <> f.vocabulary_id or c.concept_code <> f.concept_code then 'vocabulary or code differs'
           when c.domain_id <> f.domain_id then 'domain differs'
           when coalesce(c.standard_concept, '') <> coalesce(f.standard_concept, '') then 'standard flag differs'
       end as problem
from {{ ref('fixed_concepts') }} as f
left join {{ source('vocab', 'concept') }} as c using (concept_id)
where c.concept_id is null
   or c.invalid_reason is not null
   or c.vocabulary_id <> f.vocabulary_id
   or c.concept_code <> f.concept_code
   or c.domain_id <> f.domain_id
   or coalesce(c.standard_concept, '') <> coalesce(f.standard_concept, '')
