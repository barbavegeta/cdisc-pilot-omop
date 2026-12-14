-- Fields CDM v5.4 marks required are filled in every populated clinical, health-system and results table.
{%- set tables = ['person', 'observation_period', 'visit_occurrence', 'condition_occurrence', 'drug_exposure',
    'measurement', 'observation', 'death', 'location', 'care_site', 'fact_relationship', 'episode', 'episode_event',
    'cdm_source', 'metadata', 'cohort', 'cohort_definition'] %}
{%- set fields = cdm_v54_fields() %}
{%- set ns = namespace(first=true) %}
{%- for t in tables %}
{%- for c in fields[t] if c[2] %}
{{ "union all" if not ns.first }}
select '{{ t }}' as table_name, '{{ c[0] }}' as column_name, count(*) as null_rows
from {{ ref(t) }} where "{{ c[0] }}" is null
having count(*) > 0
{%- set ns.first = false %}
{%- endfor %}
{%- endfor %}
