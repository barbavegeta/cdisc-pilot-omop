-- The value maps use only fixed concepts of the specification.
select v.* from {{ ref('value_concepts') }} as v
where not exists (select 1 from {{ ref('fixed_concepts') }} as f where f.concept_id = v.concept_id)
