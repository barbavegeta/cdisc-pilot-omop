-- measurement <- LB, VS, QS and AE terms in the Measurement domain (step 3). IDs follow block, USUBJID, sequence number (C3).
{%- set cols = [
    ["block", "integer"], ["usubjid", "text"], ["person_id", "integer"],
    ["measurement_concept_id", "integer"], ["measurement_date", "date"], ["measurement_datetime", "timestamp"],
    ["measurement_type_concept_id", "integer"], ["operator_concept_id", "integer"],
    ["value_as_number", "numeric"], ["value_as_concept_id", "integer"], ["unit_concept_id", "integer"],
    ["range_low", "numeric"], ["range_high", "numeric"], ["measurement_source_value", "text"],
    ["measurement_source_concept_id", "integer"], ["unit_source_value", "text"], ["value_source_value", "text"],
    ["visitnum", "numeric"]
] + lineage_cols() %}

with person as (
    select usubjid, person_id from {{ ref('int_person') }}
),

vmap as (
    select map, source_value, concept_id from {{ ref('value_concepts') }}
),

operators as (
    select concept_name as symbol, concept_id
    from {{ ref('concept') }}
    where domain_id = 'Meas Value Operator' and vocabulary_id = 'SNOMED' and standard_concept = 'S' and invalid_reason is null
),

lb_parsed as (
    select
        l.*,
        substring(l.lbstresc from '^(<=|>=|<|>)') as op_symbol,
        case
            when l.lbstresn is not null then l.lbstresn
            when l.lbstresc ~ '^(<=|>=|<|>)\s*[0-9.]+$'
                then regexp_replace(l.lbstresc, '^(<=|>=|<|>)\s*', '')::numeric
        end as num_value
    from {{ ref('stg_sdtm__lb') }} as l
),

-- 1. Laboratory (3.13): every record has a result
lb as (
    select {{ typed_columns(cols, {
        "block": "1", "usubjid": "l.usubjid", "person_id": "p.person_id",
        "measurement_concept_id": "coalesce(t.concept_id, 0)", "measurement_date": dtc_date('l.lbdtc'),
        "measurement_datetime": dtc_timestamp('l.lbdtc'), "measurement_type_concept_id": "32856",
        "operator_concept_id": "o.concept_id", "value_as_number": "l.num_value",
        "value_as_concept_id": "case when l.num_value is null then coalesce(lv.concept_id, 0) end",
        "unit_concept_id": "case when l.lbstresu is not null then coalesce(u.concept_id, 0) end",
        "range_low": "l.lbstnrlo", "range_high": "l.lbstnrhi", "measurement_source_value": "l.lbtestcd",
        "measurement_source_concept_id": "coalesce(cd.concept_id, 0)", "unit_source_value": "l.lbstresu",
        "value_source_value": "l.lborres", "visitnum": "l.visitnum",
        "lin_domain": "'LB'", "lin_seq_var": "'LBSEQ'", "lin_seq": "l.lbseq", "lin_dtc": "l.lbdtc"
    }) }}
    from lb_parsed as l
    inner join person as p using (usubjid)
    left join {{ ref('crosswalk_lab_tests') }} as t
        on t.lbtestcd = l.lbtestcd
       and coalesce(t.lbcat, '') = coalesce(l.lbcat, '')
       and coalesce(t.lbstresu, '') = coalesce(l.lbstresu, '')
    left join {{ ref('crosswalk_lab_values') }} as lv on lv.lbtestcd = l.lbtestcd and lv.lbstresc = l.lbstresc
    left join {{ ref('crosswalk_lab_units') }} as u on u.unit = l.lbstresu
    left join {{ ref('crosswalk_cdisc_terms') }} as cd on cd.codelist = 'LBTESTCD' and cd.submission_value = l.lbtestcd
    left join operators as o on o.symbol = l.op_symbol
),

-- 2. Vital signs with a result (3.14): the 8 'NOT DONE' records have none
vs as (
    select {{ typed_columns(cols, {
        "block": "2", "usubjid": "v.usubjid", "person_id": "p.person_id",
        "measurement_concept_id": "coalesce(t.concept_id, 0)", "measurement_date": dtc_date('v.vsdtc'),
        "measurement_type_concept_id": "32809", "value_as_number": "v.vsstresn",
        "unit_concept_id": "case when v.vsstresu is not null then coalesce(u.concept_id, 0) end",
        "measurement_source_value": "v.vstestcd", "unit_source_value": "v.vsstresu",
        "value_source_value": "v.vsorres", "visitnum": "v.visitnum",
        "lin_domain": "'VS'", "lin_seq_var": "'VSSEQ'", "lin_seq": "v.vsseq", "lin_dtc": "v.vsdtc"
    }) }}
    from {{ ref('stg_sdtm__vs') }} as v
    inner join person as p using (usubjid)
    left join vmap as t
        on t.map = 'vs_test'
       and t.source_value = v.vstestcd || '|' || coalesce(v.vspos, '') || '|' || coalesce(v.vsloc, '')
    left join vmap as u on u.map = 'unit' and u.source_value = v.vsstresu
    where v.vsstresn is not null
),

-- 3. Questionnaires (3.15, D5): only the ADAS-Cog (11) total has a standard concept
qs as (
    select {{ typed_columns(cols, {
        "block": "3", "usubjid": "q.usubjid", "person_id": "p.person_id",
        "measurement_concept_id": "coalesce(t.concept_id, 0)", "measurement_date": dtc_date('q.qsdtc'),
        "measurement_type_concept_id": "case when q.qsdrvfl = 'Y' then 32880 else 32809 end",
        "value_as_number": "q.qsstresn",
        "unit_concept_id": "case when q.qsstresu is not null then coalesce(u.concept_id, 0) end",
        "measurement_source_value": "q.qstestcd", "measurement_source_concept_id": "coalesce(c.concept_id, 0)",
        "unit_source_value": "q.qsstresu", "value_source_value": "q.qsorres", "visitnum": "q.visitnum",
        "lin_domain": "'QS'", "lin_seq_var": "'QSSEQ'", "lin_seq": "q.qsseq", "lin_dtc": "q.qsdtc"
    }) }}
    from {{ ref('stg_sdtm__qs') }} as q
    inner join person as p using (usubjid)
    left join vmap as t on t.map = 'qs_test' and t.source_value = q.qstestcd
    left join vmap as u on u.map = 'unit' and u.source_value = q.qsstresu
    left join {{ ref('int_custom_concepts') }} as c on c.concept_class_id = 'QS Test' and c.concept_code = q.qstestcd
),

-- 4. AE terms whose standard concept is a laboratory or other measurement finding (C5); the concept holds the result
ae as (
    select {{ typed_columns(cols, {
        "block": "4", "usubjid": "a.usubjid", "person_id": "a.person_id",
        "measurement_concept_id": "a.condition_concept_id", "measurement_date": "a.start_date",
        "measurement_type_concept_id": "32809", "measurement_source_value": "a.aedecod",
        "measurement_source_concept_id": "0",
        "lin_domain": "'AE'", "lin_seq_var": "'AESEQ'", "lin_seq": "a.aeseq",
        "lin_start_dtc": "a.aestdtc", "lin_end_dtc": "a.aeendtc"
    }) }}
    from {{ ref('int_ae') }} as a
    where a.target_table = 'measurement'
),

unioned as (
    select * from lb
    union all select * from vs
    union all select * from qs
    union all select * from ae
),

numbered as (
    select row_number() over (order by block, usubjid, lin_seq) as measurement_id, u.*
    from unioned as u
)

select n.*, n_visit.visit_occurrence_id
from numbered as n
{{ visit_lookup('n', 'n.measurement_date') }}
