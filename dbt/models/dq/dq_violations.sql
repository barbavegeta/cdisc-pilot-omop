-- Date-logic checks, one row per violating OMOP row. severity 'error': the build produced impossible data
-- (tests fail); 'warn': a documented property of the source or of a convention, counted in the report.
{%- set events = [
    ('condition_occurrence', 'condition_occurrence_id', 'condition_start_date', 'condition_end_date'),
    ('procedure_occurrence', 'procedure_occurrence_id', 'procedure_date', 'procedure_end_date'),
    ('drug_exposure', 'drug_exposure_id', 'drug_exposure_start_date', 'drug_exposure_end_date'),
    ('measurement', 'measurement_id', 'measurement_date', 'measurement_date'),
    ('observation', 'observation_id', 'observation_date', 'observation_date'),
    ('visit_occurrence', 'visit_occurrence_id', 'visit_start_date', 'visit_end_date'),
    ('episode', 'episode_id', 'episode_start_date', 'episode_end_date')
] %}

with events as (
    {%- for table, id_col, start_col, end_col in events %}
    select '{{ table }}' as omop_table, {{ id_col }}::bigint as omop_id, person_id,
           {{ start_col }} as start_date, {{ end_col }} as end_date
    from {{ ref(table) }}
    {{ "union all" if not loop.last }}
    {%- endfor %}
),

ctx as (
    select e.*, l.sdtm_domain || coalesce(' ' || l.derived_from, '') as sdtm_source,
           p.year_of_birth, d.death_date, op.observation_period_start_date as op_start,
           op.observation_period_end_date as op_end
    from events as e
    inner join {{ ref('person') }} as p using (person_id)
    inner join {{ ref('observation_period') }} as op using (person_id)
    left join {{ ref('death') }} as d using (person_id)
    left join {{ ref('record_lineage') }} as l on l.omop_table = e.omop_table and l.omop_id = e.omop_id
)

select omop_table, omop_id, person_id, sdtm_source, 'end before start' as check_name, 'error' as severity
from ctx where end_date < start_date
union all
select omop_table, omop_id, person_id, sdtm_source, 'before year of birth', 'error'
from ctx where extract(year from start_date) < year_of_birth
union all
select omop_table, omop_id, person_id, sdtm_source, 'more than {{ var("death_grace_days") }} days after death', 'error'
from ctx where start_date > death_date + {{ var('death_grace_days') }}
union all
select omop_table, omop_id, person_id, sdtm_source, 'starts before observation period', 'warn'
from ctx where start_date < op_start
union all
select omop_table, omop_id, person_id, sdtm_source, 'ends after observation period', 'warn'
from ctx where coalesce(end_date, start_date) > op_end
union all
select 'observation_period', observation_period_id, person_id, 'DM', 'end before start', 'error'
from {{ ref('observation_period') }} where observation_period_end_date < observation_period_start_date
