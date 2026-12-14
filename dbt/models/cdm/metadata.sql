-- metadata <- TS, TI (3.25): trial summary parameters and inclusion/exclusion criteria.
with rows as (
    select 1 as src, tsparmcd || case when tsseq > 1 then ' ' || tsseq::text else '' end as name, tsval as value_as_string,
           tsparmcd as k1, tsseq as k2
    from {{ ref('stg_sdtm__ts') }}
    union all
    select 2, 'TI ' || iecat || ' ' || ietestcd, ietest, ietestcd, 0
    from {{ ref('stg_sdtm__ti') }}
),

final as (
    select row_number() over (order by src, k1, k2) as metadata_id, 0 as metadata_concept_id,
           32809 as metadata_type_concept_id, name, value_as_string
    from rows
)

{{ cdm_project('metadata', 'final', [
    'metadata_id', 'metadata_concept_id', 'metadata_type_concept_id', 'name', 'value_as_string'
]) }}
