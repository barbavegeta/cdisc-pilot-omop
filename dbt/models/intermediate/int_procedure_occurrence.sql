-- procedure_occurrence <- AE terms whose standard concept is a procedure (C5). The pilot SDTM has no PR dataset.
select
    row_number() over (order by usubjid, aeseq) as procedure_occurrence_id,
    person_id,
    condition_concept_id as procedure_concept_id,
    start_date as procedure_date,
    end_date as procedure_end_date,
    32809 as procedure_type_concept_id,
    aedecod as procedure_source_value,
    0 as procedure_source_concept_id,
    usubjid,
    aeseq,
    'AE' as lin_domain, 'AESEQ' as lin_seq_var, aeseq::numeric as lin_seq, null::text as lin_derived_from,
    aestdtc as lin_start_dtc, aeendtc as lin_end_dtc, null::text as lin_dtc
from {{ ref('int_ae') }}
where target_table = 'procedure_occurrence'
