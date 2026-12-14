-- drug_exposure <- EX, CM (step 3, sections 3.11 and 3.12). IDs follow block, USUBJID, sequence number (C3).
{%- set cols = [
    ["block", "integer"], ["usubjid", "text"], ["person_id", "integer"],
    ["drug_concept_id", "integer"], ["drug_exposure_start_date", "date"], ["drug_exposure_end_date", "date"],
    ["verbatim_end_date", "date"], ["drug_type_concept_id", "integer"], ["quantity", "numeric"],
    ["days_supply", "integer"], ["sig", "text"], ["route_concept_id", "integer"], ["drug_source_value", "text"],
    ["drug_source_concept_id", "integer"], ["route_source_value", "text"], ["dose_unit_source_value", "text"],
    ["visitnum", "numeric"], ["end_date_rule", "text"]
] + lineage_cols() %}

with person as (
    select usubjid, person_id from {{ ref('int_person') }}
),

vmap as (
    select map, source_value, concept_id from {{ ref('value_concepts') }}
),

disposition as (
    select usubjid, {{ dtc_date('dsstdtc') }} as ds_date
    from {{ ref('stg_sdtm__ds') }}
    where dscat = 'DISPOSITION EVENT'
),

ex_dates as (
    select
        e.*,
        {{ dtc_date('e.exstdtc') }} as start_date,
        {{ dtc_date('e.exendtc') }} as given_end,
        d.ds_date
    from {{ ref('stg_sdtm__ex') }} as e
    left join disposition as d using (usubjid)
),

ex_end as (
    select
        e.*,
        case
            when e.given_end is not null then e.given_end
            when e.ds_date >= e.start_date then e.ds_date
            else e.start_date
        end as end_date,
        case
            when e.given_end is not null then 'EXENDTC'
            when e.ds_date >= e.start_date then 'disposition date'
            else 'start date'
        end as end_rule
    from ex_dates as e
),

-- 1. Study drug (3.11)
ex as (
    select {{ typed_columns(cols, {
        "block": "1", "usubjid": "e.usubjid", "person_id": "p.person_id",
        "drug_concept_id": "coalesce(m.concept_id, 0)", "drug_exposure_start_date": "e.start_date",
        "drug_exposure_end_date": "e.end_date", "verbatim_end_date": "e.given_end",
        "drug_type_concept_id": "32809", "quantity": "e.end_date - e.start_date + 1",
        "days_supply": "e.end_date - e.start_date + 1",
        "sig": "e.exdose::text || ' ' || e.exdosu || ' ' || e.exdosfrq",
        "route_concept_id": "coalesce(r.concept_id, 0)", "drug_source_value": "e.extrt",
        "drug_source_concept_id": "coalesce(c.concept_id, 0)", "route_source_value": "e.exroute",
        "dose_unit_source_value": "e.exdosu", "visitnum": "e.visitnum", "end_date_rule": "e.end_rule",
        "lin_domain": "'EX'", "lin_seq_var": "'EXSEQ'", "lin_seq": "e.exseq",
        "lin_start_dtc": "e.exstdtc", "lin_end_dtc": "e.exendtc"
    }) }}
    from ex_end as e
    inner join person as p using (usubjid)
    left join vmap as m on m.map = 'product' and m.source_value = e.extrt
    left join vmap as r on r.map = 'route' and r.source_value = e.exroute
    left join {{ ref('int_custom_concepts') }} as c
        on c.concept_class_id = 'Trial Product' and c.concept_code = e.extrt || '|' || e.exdose::text || '|' || e.exdosfrm
),

cm_dates as (
    select
        c.*,
        {{ dtc_start('c.cmstdtc') }} as start_date,
        {{ dtc_end('c.cmendtc') }} as given_end,
        op.observation_period_end_date as period_end,
        p.person_id
    from {{ ref('stg_sdtm__cm') }} as c
    inner join person as p using (usubjid)
    inner join {{ ref('int_observation_period') }} as op using (person_id)
    where c.cmstdtc is not null
),

-- 2. Concomitant medications with a start date (3.12); no end date -> end of observation period (D4)
cm as (
    select {{ typed_columns(cols, {
        "block": "2", "usubjid": "c.usubjid", "person_id": "c.person_id",
        "drug_concept_id": "coalesce(t.concept_id, 0)", "drug_exposure_start_date": "c.start_date",
        "drug_exposure_end_date": "coalesce(c.given_end, greatest(c.period_end, c.start_date))",
        "verbatim_end_date": dtc_date('c.cmendtc'), "drug_type_concept_id": "32809",
        "sig": "nullif(concat_ws(' ', c.cmdose::text, c.cmdosu, c.cmdosfrq), '')",
        "route_concept_id": "case when c.cmroute is not null then coalesce(r.concept_id, 0) end",
        "drug_source_value": "c.cmtrt", "drug_source_concept_id": "0", "route_source_value": "c.cmroute",
        "dose_unit_source_value": "c.cmdosu",
        "end_date_rule": "case when c.given_end is not null then 'CMENDTC' when c.period_end >= c.start_date then 'observation period end (D4)' else 'start date (starts after period end)' end",
        "lin_domain": "'CM'", "lin_seq_var": "'CMSEQ'", "lin_seq": "c.cmseq",
        "lin_start_dtc": "c.cmstdtc", "lin_end_dtc": "c.cmendtc"
    }) }}
    from cm_dates as c
    left join {{ ref('crosswalk_drug_terms') }} as t
        on upper(t.term) = upper(coalesce(nullif(c.cmdecod, 'UNCODED'), c.cmtrt))
    left join vmap as r on r.map = 'route' and r.source_value = c.cmroute
),

unioned as (
    select * from ex
    union all select * from cm
),

numbered as (
    select row_number() over (order by block, usubjid, lin_seq) as drug_exposure_id, u.*
    from unioned as u
)

select n.*, n_visit.visit_occurrence_id
from numbered as n
{{ visit_lookup('n', 'n.drug_exposure_start_date') }}
