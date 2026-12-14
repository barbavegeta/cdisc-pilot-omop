-- Treatment elements of SE as Treatment Regimen episodes (3.20).
select
    row_number() over (order by s.usubjid, s.seseq) as episode_id,
    p.person_id,
    s.usubjid,
    s.seseq,
    32531 as episode_concept_id,
    {{ dtc_date('s.sestdtc') }} as episode_start_date,
    {{ dtc_date('s.seendtc') }} as episode_end_date,
    row_number() over (partition by s.usubjid order by s.seseq) as episode_number,
    coalesce(m.concept_id, 0) as episode_object_concept_id,
    32809 as episode_type_concept_id,
    s.etcd as episode_source_value,
    coalesce(c.concept_id, 0) as episode_source_concept_id,
    'SE' as lin_domain, 'SESEQ' as lin_seq_var, s.seseq::numeric as lin_seq, null::text as lin_derived_from,
    s.sestdtc as lin_start_dtc, s.seendtc as lin_end_dtc, null::text as lin_dtc
from {{ ref('stg_sdtm__se') }} as s
inner join {{ ref('int_person') }} as p using (usubjid)
left join {{ ref('value_concepts') }} as m on m.map = 'element' and m.source_value = s.etcd
left join {{ ref('int_custom_concepts') }} as c on c.concept_class_id = 'Trial Element' and c.concept_code = s.etcd
where s.etcd in ('PBO', 'LO', 'HIS', 'HIM', 'HIE')
