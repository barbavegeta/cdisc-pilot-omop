-- condition_occurrence <- AE (step 3, section 3.6).
select
    row_number() over (order by usubjid, aeseq) as condition_occurrence_id,
    person_id,
    condition_concept_id,
    start_date as condition_start_date,
    end_date as condition_end_date,
    32809 as condition_type_concept_id,
    aedecod as condition_source_value,
    0 as condition_source_concept_id,
    usubjid,
    aeseq,
    'AE' as lin_domain, 'AESEQ' as lin_seq_var, aeseq::numeric as lin_seq, null::text as lin_derived_from,
    aestdtc as lin_start_dtc, aeendtc as lin_end_dtc, null::text as lin_dtc
from {{ ref('int_ae') }}
where target_table = 'condition_occurrence'
