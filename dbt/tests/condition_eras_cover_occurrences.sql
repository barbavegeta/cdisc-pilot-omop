-- Each condition_occurrence with a concept falls in exactly one condition_era, and the era counts add up (C8).
select o.condition_occurrence_id::bigint as id, 'eras containing the record: ' || count(e.condition_era_id) as problem
from {{ ref('condition_occurrence') }} as o
left join {{ ref('condition_era') }} as e
    on e.person_id = o.person_id and e.condition_concept_id = o.condition_concept_id
   and o.condition_start_date between e.condition_era_start_date and e.condition_era_end_date
where o.condition_concept_id <> 0
group by o.condition_occurrence_id
having count(e.condition_era_id) <> 1
union all
select null, 'era counts ' || e.n || ', records ' || o.n
from (select coalesce(sum(condition_occurrence_count), 0) as n from {{ ref('condition_era') }}) as e
cross join (select count(*) as n from {{ ref('condition_occurrence') }} where condition_concept_id <> 0) as o
where e.n <> o.n
