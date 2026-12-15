-- Every *_concept_id value in the populated CDM tables exists in the concept table (0 included: OMOP's 'No
-- matching concept'; NULL allowed where the field is optional).
{%- set tables = ['person', 'observation_period', 'visit_occurrence', 'condition_occurrence', 'procedure_occurrence', 'drug_exposure',
    'measurement', 'observation', 'death', 'location', 'fact_relationship', 'episode', 'episode_event',
    'cdm_source', 'metadata', 'cohort_definition'] %}
{%- set fields = cdm_v54_fields() %}
{%- set ns = namespace(first=true) %}
{%- for t in tables %}
{%- for c in fields[t] if c[0].endswith('_concept_id') %}
{{ "union all" if not ns.first }}
select '{{ t }}' as table_name, '{{ c[0] }}' as column_name, x."{{ c[0] }}" as concept_id, count(*) as records
from {{ ref(t) }} as x
where x."{{ c[0] }}" is not null and x."{{ c[0] }}" <> 0
  and not exists (select 1 from {{ ref('concept') }} as k where k.concept_id = x."{{ c[0] }}")
group by 1, 2, 3
{%- set ns.first = false %}
{%- endfor %}
{%- endfor %}
