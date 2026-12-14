select domain_id, domain_name, domain_concept_id from {{ source('vocab', 'domain') }}
