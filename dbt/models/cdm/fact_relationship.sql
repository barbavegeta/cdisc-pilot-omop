-- fact_relationship <- RELREC (3.19): each AE that led to discontinuation, linked both ways to its DS record.
with rel as (
    select usubjid, relid, rdomain, idvarval::numeric as seq from {{ ref('stg_sdtm__relrec') }}
),

ae as (
    select r.relid, r.usubjid,
           coalesce(c.condition_occurrence_id, o.observation_id, p.procedure_occurrence_id, m.measurement_id) as fact_id,
           case
               when c.condition_occurrence_id is not null then 19
               when o.observation_id is not null then 27
               when p.procedure_occurrence_id is not null then 10
               else 21
           end as domain_concept_id
    from rel as r
    left join {{ ref('int_condition_occurrence') }} as c on c.usubjid = r.usubjid and c.aeseq = r.seq
    left join {{ ref('int_observation') }} as o on o.block = 7 and o.usubjid = r.usubjid and o.lin_seq = r.seq
    left join {{ ref('int_procedure_occurrence') }} as p on p.usubjid = r.usubjid and p.aeseq = r.seq
    left join {{ ref('int_measurement') }} as m on m.block = 4 and m.usubjid = r.usubjid and m.lin_seq = r.seq
    where r.rdomain = 'AE'
),

ds as (
    select r.relid, r.usubjid, o.observation_id as fact_id, 27 as domain_concept_id
    from rel as r
    inner join {{ ref('int_observation') }} as o on o.block = 9 and o.usubjid = r.usubjid and o.lin_seq = r.seq
    where r.rdomain = 'DS'
),

final as (
    select ae.domain_concept_id as domain_concept_id_1, ae.fact_id as fact_id_1,
           ds.domain_concept_id as domain_concept_id_2, ds.fact_id as fact_id_2,
           45754811 as relationship_concept_id
    from ae inner join ds using (relid, usubjid)
    union all
    select ds.domain_concept_id, ds.fact_id, ae.domain_concept_id, ae.fact_id, 45754810
    from ae inner join ds using (relid, usubjid)
)

{{ cdm_project('fact_relationship', 'final', [
    'domain_concept_id_1', 'fact_id_1', 'domain_concept_id_2', 'fact_id_2', 'relationship_concept_id'
]) }}
