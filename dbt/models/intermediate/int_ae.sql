-- AE records with their mapped concept (convention C5), completed dates (C2) and target table: a term whose
-- standard concept is in the Observation domain goes to observation, every other term to condition_occurrence.
with xw as (
    select upper(term) as term, concept_id from {{ ref('crosswalk_condition_terms') }}
)

select
    p.person_id,
    ae.*,
    coalesce(xw.concept_id, 0) as condition_concept_id,
    case when c.domain_id = 'Observation' then 'observation' else 'condition_occurrence' end as target_table,
    {{ dtc_start('ae.aestdtc') }} as start_date,
    {{ dtc_end('ae.aeendtc') }} as end_date
from {{ ref('stg_sdtm__ae') }} as ae
inner join {{ ref('int_person') }} as p using (usubjid)
left join xw on xw.term = upper(ae.aedecod)
left join {{ ref('concept') }} as c on c.concept_id = xw.concept_id
