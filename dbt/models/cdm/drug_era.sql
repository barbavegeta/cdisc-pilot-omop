-- drug_era <- drug_exposure: OHDSI era logic per RxNorm ingredient, 30-day gap (C8). gap_days: days inside the era
-- without exposure, from the exposures collapsed where they overlap.
with spans as (
    select d.person_id, i.concept_id as drug_concept_id, d.drug_exposure_start_date as start_date,
           d.drug_exposure_end_date as end_date, 1 as n, 0 as days
    from {{ ref('drug_exposure') }} as d
    inner join {{ ref('concept_ancestor') }} as a on a.descendant_concept_id = d.drug_concept_id
    inner join {{ ref('concept') }} as i
        on i.concept_id = a.ancestor_concept_id and i.concept_class_id = 'Ingredient' and i.standard_concept = 'S'
       and i.vocabulary_id in ('RxNorm', 'RxNorm Extension')
    where d.drug_concept_id <> 0
),

merged as (
    {{ collapse_eras('spans', 'person_id, drug_concept_id', 0) }}
),

exposed as (
    select person_id, drug_concept_id, start_date, end_date, n, end_date - start_date as days from merged
),

eras as (
    {{ collapse_eras('exposed', 'person_id, drug_concept_id', 30) }}
),

final as (
    select
        row_number() over (order by person_id, drug_concept_id, start_date) as drug_era_id,
        person_id, drug_concept_id, start_date as drug_era_start_date, end_date as drug_era_end_date,
        n as drug_exposure_count, end_date - start_date - days as gap_days
    from eras
)

{{ cdm_project('drug_era', 'final', [
    'drug_era_id', 'person_id', 'drug_concept_id', 'drug_era_start_date', 'drug_era_end_date',
    'drug_exposure_count', 'gap_days'
]) }}
