-- The CDISCPILOT01 custom vocabulary (step 3, section 7): non-standard concepts used only in
-- *_source_concept_id fields. IDs from var custom_concept_start, in a fixed order: group, then key.
with groups as (
    select 1 as group_order, 'QS Test' as concept_class_id, 'Measurement' as domain_id,
           qstestcd as concept_code, null::numeric as sort_num,
           min(qscat) || ': ' || coalesce(min(qsscat) || ': ', '') || min(qstest) as concept_name
    from {{ ref('stg_sdtm__qs') }}
    group by qstestcd

    union all
    select 2, 'Planned Visit', 'Visit', visitnum::text, visitnum, min(visit)
    from {{ ref('stg_sdtm__sv') }}
    group by visitnum

    union all
    select 3, 'Trial Arm', 'Observation', armcd, null::numeric, min(arm)
    from {{ ref('stg_sdtm__dm') }}
    where armcd <> 'Scrnfail'
    group by armcd

    union all
    select distinct 4, 'Trial Product', 'Drug',
           extrt || '|' || exdose::text || '|' || exdosfrm, null::numeric,
           extrt || ' ' || exdose::text || ' ' || exdosu || ' ' || exdosfrm || ' ' || exdosfrq
    from {{ ref('stg_sdtm__ex') }}

    union all
    select distinct 5, 'Disposition', 'Observation', dsdecod, null::numeric, 'Disposition: ' || dsdecod
    from {{ ref('stg_sdtm__ds') }}
    where dscat = 'DISPOSITION EVENT'

    union all
    select 6, 'Trial Element', 'Episode', etcd, null::numeric, min(element)
    from {{ ref('stg_sdtm__se') }}
    where etcd in ('PBO', 'LO', 'HIS', 'HIM', 'HIE')
    group by etcd

    union all
    select 7, 'AE Attribute', 'Observation', code, null::numeric, name
    from (values
        ('AESER', 'Adverse event: serious event'),
        ('AEREL', 'Adverse event: causality'),
        ('AEOUT', 'Adverse event: outcome'),
        ('AESCAN', 'Adverse event: involves cancer'),
        ('AESCONG', 'Adverse event: congenital anomaly or birth defect'),
        ('AESDISAB', 'Adverse event: persistent or significant disability/incapacity'),
        ('AESHOSP', 'Adverse event: requires or prolongs hospitalization'),
        ('AESLIFE', 'Adverse event: life threatening'),
        ('AESOD', 'Adverse event: occurred with overdose')
    ) as a (code, name)
)

select
    ({{ var('custom_concept_start') }} - 1
        + row_number() over (order by group_order, sort_num nulls last, concept_code))::integer as concept_id,
    concept_name,
    domain_id,
    'CDISCPILOT01' as vocabulary_id,
    concept_class_id,
    cast(null as text) as standard_concept,
    concept_code,
    date '1970-01-01' as valid_start_date,
    date '2099-12-31' as valid_end_date,
    cast(null as text) as invalid_reason
from groups
