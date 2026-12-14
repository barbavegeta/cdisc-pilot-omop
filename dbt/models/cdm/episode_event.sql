-- episode_event <- EX, SE (3.21): each study-drug exposure joins the treatment episode whose dates contain its
-- start (the later episode when an element boundary falls on the start date).
with final as (
    select e.episode_id, d.drug_exposure_id as event_id, 1147094 as episode_event_field_concept_id
    from {{ ref('int_drug_exposure') }} as d
    inner join lateral (
        select ep.episode_id
        from {{ ref('int_episode') }} as ep
        where ep.usubjid = d.usubjid
          and d.drug_exposure_start_date between ep.episode_start_date and ep.episode_end_date
        order by ep.episode_start_date desc, ep.episode_id desc
        limit 1
    ) as e on true
    where d.block = 1
)

{{ cdm_project('episode_event', 'final', ['episode_id', 'event_id', 'episode_event_field_concept_id']) }}
