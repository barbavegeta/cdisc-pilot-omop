-- observation <- DM, SC, MH, AE, DS, SUPPDS (step 3, sections 3.7, 3.9 to 3.11, 3.17 to 3.19).
-- Blocks are numbered in the order of the specification; IDs follow block, USUBJID, sequence number, sub-row
-- (C3). Linked rows (C6) name their parent by (table, block, sequence number) and get its ID at the end.
{%- set cols = [
    ["block", "integer"], ["sub", "integer"], ["usubjid", "text"], ["person_id", "integer"],
    ["observation_concept_id", "integer"], ["observation_date", "date"], ["observation_type_concept_id", "integer"],
    ["value_as_number", "numeric"], ["value_as_string", "text"], ["value_as_concept_id", "integer"],
    ["qualifier_source_value", "text"], ["observation_source_value", "text"],
    ["observation_source_concept_id", "integer"], ["value_source_value", "text"],
    ["visitnum", "numeric"], ["visit_ref_date", "date"],
    ["parent_table", "text"], ["parent_block", "integer"], ["parent_seq", "numeric"]
] + lineage_cols() %}

with person as (
    select * from {{ ref('int_person') }}
),

period as (
    select person_id, observation_period_start_date from {{ ref('int_observation_period') }}
),

custom as (
    select concept_class_id, concept_code, concept_id from {{ ref('int_custom_concepts') }}
),

vmap as (
    select map, source_value, concept_id from {{ ref('value_concepts') }}
),

term_map as (
    select upper(term) as term, concept_id from {{ ref('crosswalk_condition_terms') }}
),

first_sv as (
    select distinct on (usubjid) usubjid, svstdtc
    from {{ ref('stg_sdtm__sv') }}
    order by usubjid, svstdtc
),

-- 1. Enrolment, one per subject (3.18)
enrolment as (
    select {{ typed_columns(cols, {
        "block": "1", "sub": "0", "usubjid": "p.usubjid", "person_id": "p.person_id",
        "observation_concept_id": "37017402", "observation_date": "p.first_visit_date",
        "observation_type_concept_id": "32809", "value_as_string": "p.studyid",
        "lin_domain": "'DM'", "lin_derived_from": "'STUDYID'", "lin_dtc": "sv.svstdtc"
    }) }}
    from person as p
    left join first_sv as sv using (usubjid)
),

-- 2. Planned (sub 1) and actual (sub 2) arm, randomised subjects only (3.18)
arms as (
    select {{ typed_columns(cols, {
        "block": "2", "sub": "a.sub", "usubjid": "p.usubjid", "person_id": "p.person_id",
        "observation_concept_id": "618771", "observation_date": "p.rfstdt",
        "observation_type_concept_id": "32809", "value_as_string": "a.arm",
        "qualifier_source_value": "a.kind", "observation_source_value": "a.armcd",
        "observation_source_concept_id": "coalesce(c.concept_id, 0)",
        "lin_domain": "'DM'", "lin_derived_from": "a.variable", "lin_dtc": "p.rfstdtc"
    }) }}
    from person as p
    cross join lateral (values
        (1, 'PLANNED', p.armcd, p.arm, 'ARMCD'),
        (2, 'ACTUAL', p.actarmcd, p.actarm, 'ACTARMCD')
    ) as a (sub, kind, armcd, arm, variable)
    left join custom as c on c.concept_class_id = 'Trial Arm' and c.concept_code = a.armcd
    where p.armcd <> 'Scrnfail'
),

-- 3. Subject characteristics (3.16)
sc as (
    select {{ typed_columns(cols, {
        "block": "3", "sub": "0", "usubjid": "s.usubjid", "person_id": "p.person_id",
        "observation_concept_id": "coalesce(m.concept_id, 0)", "observation_date": dtc_date('s.scdtc'),
        "observation_type_concept_id": "32809", "value_as_number": "s.scstresn",
        "observation_source_value": "s.sctestcd", "value_source_value": "s.scorres",
        "lin_domain": "'SC'", "lin_seq_var": "'SCSEQ'", "lin_seq": "s.scseq", "lin_dtc": "s.scdtc"
    }) }}
    from {{ ref('stg_sdtm__sc') }} as s
    inner join person as p using (usubjid)
    left join vmap as m on m.map = 'sc_test' and m.source_value = s.sctestcd
),

mh as (
    -- the primary diagnosis records have no MHDECOD; their term is in MHTERM
    select m.*, coalesce(m.mhdecod, m.mhterm) as term, p.person_id, op.observation_period_start_date
    from {{ ref('stg_sdtm__mh') }} as m
    inner join person as p using (usubjid)
    inner join period as op using (person_id)
),

-- 4. Medical history: CDM v5.4 convention, dated at the start of the observation period (D2, 3.9)
mh_main as (
    select {{ typed_columns(cols, {
        "block": "4", "sub": "0", "usubjid": "m.usubjid", "person_id": "m.person_id",
        "observation_concept_id": "43054928", "observation_date": "m.observation_period_start_date",
        "observation_type_concept_id": "32809", "value_as_concept_id": "coalesce(t.concept_id, 0)",
        "qualifier_source_value": "m.mhcat", "observation_source_value": "m.term",
        "visitnum": "m.visitnum", "visit_ref_date": dtc_date('m.mhdtc'),
        "lin_domain": "'MH'", "lin_seq_var": "'MHSEQ'", "lin_seq": "m.mhseq", "lin_dtc": "m.mhdtc"
    }) }}
    from mh as m
    left join term_map as t on t.term = upper(m.term)
),

-- 5. Medical history severity, linked to its MH record (C6, 3.10)
mh_severity as (
    select {{ typed_columns(cols, {
        "block": "5", "sub": "0", "usubjid": "m.usubjid", "person_id": "m.person_id",
        "observation_concept_id": "1988572", "observation_date": "m.observation_period_start_date",
        "observation_type_concept_id": "32809", "value_as_concept_id": "coalesce(v.concept_id, 0)",
        "observation_source_value": "'MHSEV'", "value_source_value": "m.mhsev",
        "parent_table": "'observation'", "parent_block": "4", "parent_seq": "m.mhseq",
        "lin_domain": "'MH'", "lin_seq_var": "'MHSEQ'", "lin_seq": "m.mhseq", "lin_derived_from": "'MHSEV'",
        "lin_dtc": "m.mhdtc"
    }) }}
    from mh as m
    left join vmap as v on v.map = 'severity' and v.source_value = m.mhsev
    where m.mhsev is not null
),

-- 6. Medical history onset date, linked to its MH record (D2, C6, 3.11)
mh_onset as (
    select {{ typed_columns(cols, {
        "block": "6", "sub": "0", "usubjid": "m.usubjid", "person_id": "m.person_id",
        "observation_concept_id": "4181873", "observation_date": dtc_start('m.mhstdtc'),
        "observation_type_concept_id": "32809", "value_as_string": "m.mhstdtc",
        "observation_source_value": "'MHSTDTC'",
        "parent_table": "'observation'", "parent_block": "4", "parent_seq": "m.mhseq",
        "lin_domain": "'MH'", "lin_seq_var": "'MHSEQ'", "lin_seq": "m.mhseq", "lin_derived_from": "'MHSTDTC'",
        "lin_start_dtc": "m.mhstdtc"
    }) }}
    from mh as m
    where m.mhstdtc is not null
),

ae as (
    select * from {{ ref('int_ae') }}
),

-- 7. AE terms whose standard concept is in the Observation domain (C5)
ae_routed as (
    select {{ typed_columns(cols, {
        "block": "7", "sub": "0", "usubjid": "a.usubjid", "person_id": "a.person_id",
        "observation_concept_id": "a.condition_concept_id", "observation_date": "a.start_date",
        "observation_type_concept_id": "32809", "observation_source_value": "a.aedecod",
        "lin_domain": "'AE'", "lin_seq_var": "'AESEQ'", "lin_seq": "a.aeseq",
        "lin_start_dtc": "a.aestdtc", "lin_end_dtc": "a.aeendtc"
    }) }}
    from ae as a
    where a.target_table = 'observation'
),

-- 8. AE attributes, linked to the AE (C6, 3.7). Seriousness criteria only when 'Y'.
ae_attr_long as (
    select a.*, x.sub, x.variable, x.val, x.vmap_name
    from ae as a
    cross join lateral (values
        (1, 'AESEV', a.aesev, 'severity'),
        (2, 'AESER', a.aeser, 'yes_no'),
        (3, 'AEREL', a.aerel, null),
        (4, 'AEOUT', a.aeout, 'ae_outcome'),
        (5, 'AESCAN', a.aescan, 'yes_no'),
        (6, 'AESCONG', a.aescong, 'yes_no'),
        (7, 'AESDISAB', a.aesdisab, 'yes_no'),
        (8, 'AESHOSP', a.aeshosp, 'yes_no'),
        (9, 'AESLIFE', a.aeslife, 'yes_no'),
        (10, 'AESOD', a.aesod, 'yes_no')
    ) as x (sub, variable, val, vmap_name)
    where x.val is not null
      and (x.sub <= 4 or x.val = 'Y')
),

ae_attr as (
    select {{ typed_columns(cols, {
        "block": "8", "sub": "l.sub", "usubjid": "l.usubjid", "person_id": "l.person_id",
        "observation_concept_id": "case when l.variable = 'AESEV' then 1988572 else 0 end",
        "observation_date": "l.start_date", "observation_type_concept_id": "32809",
        "value_as_string": "case when l.variable = 'AEREL' then l.val end",
        "value_as_concept_id": "case when l.vmap_name is not null then coalesce(v.concept_id, 0) end",
        "observation_source_value": "l.variable",
        "observation_source_concept_id": "coalesce(c.concept_id, 0)", "value_source_value": "l.val",
        "parent_table": "l.target_table", "parent_block": "7", "parent_seq": "l.aeseq",
        "lin_domain": "'AE'", "lin_seq_var": "'AESEQ'", "lin_seq": "l.aeseq", "lin_derived_from": "l.variable",
        "lin_start_dtc": "l.aestdtc"
    }) }}
    from ae_attr_long as l
    left join vmap as v on v.map = l.vmap_name and v.source_value = l.val
    left join custom as c on c.concept_class_id = 'AE Attribute' and c.concept_code = l.variable
),

-- 9. Disposition events (3.17); OTHER EVENT records are not loaded
ds as (
    select {{ typed_columns(cols, {
        "block": "9", "sub": "0", "usubjid": "d.usubjid", "person_id": "p.person_id",
        "observation_concept_id": "coalesce(v.concept_id, 0)", "observation_date": dtc_date('d.dsstdtc'),
        "observation_type_concept_id": "32809",
        "value_as_string": "case when v.concept_id = 37470332 then d.dsdecod end",
        "observation_source_value": "d.dsdecod", "observation_source_concept_id": "coalesce(c.concept_id, 0)",
        "value_source_value": "d.dsterm", "visitnum": "d.visitnum", "visit_ref_date": dtc_date('d.dsstdtc'),
        "lin_domain": "'DS'", "lin_seq_var": "'DSSEQ'", "lin_seq": "d.dsseq", "lin_start_dtc": "d.dsstdtc"
    }) }}
    from {{ ref('stg_sdtm__ds') }} as d
    inner join person as p using (usubjid)
    left join vmap as v on v.map = 'ds_decod' and v.source_value = d.dsdecod
    left join custom as c on c.concept_class_id = 'Disposition' and c.concept_code = d.dsdecod
    where d.dscat = 'DISPOSITION EVENT'
),

-- 10. SUPPDS entry criteria not met, linked to its DS record (C6, 3.17)
suppds as (
    select {{ typed_columns(cols, {
        "block": "10", "sub": "0", "usubjid": "s.usubjid", "person_id": "p.person_id",
        "observation_concept_id": "40480675", "observation_date": dtc_date('d.dsstdtc'),
        "observation_type_concept_id": "32809", "value_as_string": "s.qval",
        "observation_source_value": "s.qlabel",
        "parent_table": "'observation'", "parent_block": "9", "parent_seq": "s.idvarval::numeric",
        "lin_domain": "'SUPPDS'", "lin_seq_var": "'DSSEQ'", "lin_seq": "s.idvarval::numeric",
        "lin_derived_from": "s.qnam", "lin_start_dtc": "d.dsstdtc"
    }) }}
    from {{ ref('stg_sdtm__suppds') }} as s
    inner join person as p using (usubjid)
    inner join {{ ref('stg_sdtm__ds') }} as d on d.usubjid = s.usubjid and d.dsseq = s.idvarval::numeric
    where s.qnam = 'ENTCRIT'
),

unioned as (
    select * from enrolment
    union all select * from arms
    union all select * from sc
    union all select * from mh_main
    union all select * from mh_severity
    union all select * from mh_onset
    union all select * from ae_routed
    union all select * from ae_attr
    union all select * from ds
    union all select * from suppds
),

numbered as (
    select
        row_number() over (order by block, usubjid, lin_seq nulls first, sub) as observation_id,
        u.*
    from unioned as u
)

select
    n.*,
    n_visit.visit_occurrence_id,
    case
        when n.parent_table = 'observation' then parent_obs.observation_id
        when n.parent_table = 'condition_occurrence' then parent_cond.condition_occurrence_id
        when n.parent_table = 'procedure_occurrence' then parent_proc.procedure_occurrence_id
        when n.parent_table = 'measurement' then parent_meas.measurement_id
    end as observation_event_id,
    case
        when n.parent_table = 'observation' then 1147165
        when n.parent_table = 'condition_occurrence' then 1147127
        when n.parent_table = 'procedure_occurrence' then 1147082
        when n.parent_table = 'measurement' then 1147138
    end as obs_event_field_concept_id
from numbered as n
left join numbered as parent_obs
    on n.parent_table = 'observation'
   and parent_obs.block = n.parent_block
   and parent_obs.usubjid = n.usubjid
   and parent_obs.lin_seq = n.parent_seq
   and parent_obs.sub = 0
left join {{ ref('int_condition_occurrence') }} as parent_cond
    on n.parent_table = 'condition_occurrence'
   and parent_cond.usubjid = n.usubjid
   and parent_cond.aeseq = n.parent_seq
left join {{ ref('int_procedure_occurrence') }} as parent_proc
    on n.parent_table = 'procedure_occurrence'
   and parent_proc.usubjid = n.usubjid
   and parent_proc.aeseq = n.parent_seq
left join {{ ref('int_measurement') }} as parent_meas
    on n.parent_table = 'measurement'
   and parent_meas.block = 4
   and parent_meas.usubjid = n.usubjid
   and parent_meas.lin_seq = n.parent_seq
{{ visit_lookup('n', 'coalesce(n.visit_ref_date, n.observation_date)') }}
