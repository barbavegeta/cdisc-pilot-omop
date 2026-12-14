-- One visit_occurrence per SV record (3,559), keyed in the order USUBJID, VISITNUM, visit date (C3).
select
    row_number() over (order by sv.usubjid, sv.visitnum, sv.svstdtc) as visit_occurrence_id,
    p.person_id,
    sv.usubjid,
    sv.visitnum,
    sv.visit,
    p.care_site_id,
    {{ dtc_date('sv.svstdtc') }} as visit_start_date,
    coalesce({{ dtc_date('sv.svendtc') }}, {{ dtc_date('sv.svstdtc') }}) as visit_end_date,
    case when sv.visit like '%(T)' then 722455 else 9202 end as visit_concept_id,
    sv.svstdtc,
    sv.svendtc
from {{ ref('stg_sdtm__sv') }} as sv
inner join {{ ref('int_person') }} as p using (usubjid)
