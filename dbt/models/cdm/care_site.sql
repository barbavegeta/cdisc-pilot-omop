-- care_site <- DM.SITEID (3.3): one row per site.
with final as (
    select distinct care_site_id, siteid as care_site_source_value, 1 as location_id
    from {{ ref('int_person') }}
)

{{ cdm_project('care_site', 'final', ['care_site_id', 'care_site_source_value', 'location_id']) }}
