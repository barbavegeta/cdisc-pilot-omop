-- death <- DM, AE (step 3, section 3.8). Cause: the subject's first AE with AESDTH = Y.
with fatal_ae as (
    select distinct on (usubjid) usubjid, condition_concept_id, aedecod
    from {{ ref('int_ae') }}
    where aesdth = 'Y'
    order by usubjid, aeseq
)

select
    p.person_id,
    {{ dtc_end('p.dthdtc') }} as death_date,
    32809 as death_type_concept_id,
    f.condition_concept_id as cause_concept_id,
    f.aedecod as cause_source_value,
    p.usubjid,
    'DM' as lin_domain, null::text as lin_seq_var, null::numeric as lin_seq, 'DTHDTC'::text as lin_derived_from,
    null::text as lin_start_dtc, null::text as lin_end_dtc, p.dthdtc as lin_dtc
from {{ ref('int_person') }} as p
left join fatal_ae as f using (usubjid)
where p.dthdtc is not null
