-- AE records with their mapped concept (convention C5), completed dates (C2) and target table, which follows the
-- domain of the standard concept. Terms without a concept stay in condition_occurrence.
with xw as (
    select upper(term) as term, concept_id from {{ ref('crosswalk_condition_terms') }}
)

select
    p.person_id,
    ae.*,
    coalesce(xw.concept_id, 0) as condition_concept_id,
    case c.domain_id
        when 'Observation' then 'observation'
        when 'Procedure' then 'procedure_occurrence'
        when 'Measurement' then 'measurement'
        else 'condition_occurrence'
    end as target_table,
    {{ dtc_start('ae.aestdtc') }} as start_date,
    {{ dtc_end('ae.aeendtc') }} as end_date
from {{ ref('stg_sdtm__ae') }} as ae
inner join {{ ref('int_person') }} as p using (usubjid)
left join xw on xw.term = upper(ae.aedecod)
left join {{ ref('concept') }} as c on c.concept_id = xw.concept_id
