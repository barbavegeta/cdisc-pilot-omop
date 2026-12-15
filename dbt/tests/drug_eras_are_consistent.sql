-- Drug eras of one person and ingredient are more than 30 days apart, and gap days stay inside the era (C8).
select drug_era_id, 'next era starts within 30 days' as problem
from (
    select drug_era_id, drug_era_end_date,
           lead(drug_era_start_date) over (partition by person_id, drug_concept_id order by drug_era_start_date) as next_start
    from {{ ref('drug_era') }}
) as e
where next_start <= drug_era_end_date + 30
union all
select drug_era_id, 'gap_days out of range' from {{ ref('drug_era') }}
where gap_days < 0 or gap_days > drug_era_end_date - drug_era_start_date
