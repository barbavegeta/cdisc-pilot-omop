-- person <- DM (step 3, section 3.1).
with final as (
    select
        p.person_id,
        coalesce(g.concept_id, 0) as gender_concept_id,
        -- DM has no birth date: year of first dose (screen failures: first visit) minus AGE (3.1)
        extract(year from coalesce(p.rfstdt, p.first_visit_date))::integer - p.age as year_of_birth,
        coalesce(r.concept_id, 0) as race_concept_id,
        coalesce(e.concept_id, 0) as ethnicity_concept_id,
        1 as location_id,
        p.care_site_id,
        p.usubjid as person_source_value,
        p.sex as gender_source_value,
        coalesce(cg.concept_id, 0) as gender_source_concept_id,
        p.race as race_source_value,
        coalesce(cr.concept_id, 0) as race_source_concept_id,
        p.ethnic as ethnicity_source_value,
        coalesce(ce.concept_id, 0) as ethnicity_source_concept_id
    from {{ ref('int_person') }} as p
    left join {{ ref('value_concepts') }} as g on g.map = 'sex' and g.source_value = p.sex
    left join {{ ref('value_concepts') }} as r on r.map = 'race' and r.source_value = p.race
    left join {{ ref('value_concepts') }} as e on e.map = 'ethnic' and e.source_value = p.ethnic
    left join {{ ref('crosswalk_cdisc_terms') }} as cg on cg.codelist = 'SEX' and cg.submission_value = p.sex
    left join {{ ref('crosswalk_cdisc_terms') }} as cr on cr.codelist = 'RACE' and cr.submission_value = p.race
    left join {{ ref('crosswalk_cdisc_terms') }} as ce on ce.codelist = 'ETHNIC' and ce.submission_value = p.ethnic
)

{{ cdm_project('person', 'final', [
    'person_id', 'gender_concept_id', 'year_of_birth', 'race_concept_id', 'ethnicity_concept_id', 'location_id',
    'care_site_id', 'person_source_value', 'gender_source_value', 'gender_source_concept_id', 'race_source_value',
    'race_source_concept_id', 'ethnicity_source_value', 'ethnicity_source_concept_id'
]) }}
