-- location <- DM.COUNTRY (3.2): a single row.
with final as (
    select 1 as location_id, coalesce(c.concept_id, 0) as country_concept_id, d.country as country_source_value
    from (select distinct country from {{ ref('stg_sdtm__dm') }}) as d
    left join {{ ref('value_concepts') }} as c on c.map = 'country' and c.source_value = d.country
)

{{ cdm_project('location', 'final', ['location_id', 'country_concept_id', 'country_source_value']) }}
