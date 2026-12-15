-- Mapping coverage per OMOP table, SDTM source and concept field: records, records with a non-zero concept.
{%- set checks = [
    ('person', 'gender_concept_id', 'DM'), ('person', 'race_concept_id', 'DM'),
    ('person', 'ethnicity_concept_id', 'DM'), ('visit_occurrence', 'visit_concept_id', 'SV'),
    ('condition_occurrence', 'condition_concept_id', none), ('procedure_occurrence', 'procedure_concept_id', none),
    ('drug_exposure', 'drug_concept_id', none),
    ('drug_exposure', 'route_concept_id', none), ('measurement', 'measurement_concept_id', none),
    ('measurement', 'unit_concept_id', none), ('observation', 'observation_concept_id', none),
    ('observation', 'value_as_concept_id', none), ('death', 'cause_concept_id', 'DM'),
    ('episode', 'episode_object_concept_id', 'SE')
] %}
{%- set id_cols = {'person': 'person_id', 'visit_occurrence': 'visit_occurrence_id',
    'condition_occurrence': 'condition_occurrence_id', 'procedure_occurrence': 'procedure_occurrence_id', 'drug_exposure': 'drug_exposure_id',
    'measurement': 'measurement_id', 'observation': 'observation_id', 'death': 'person_id', 'episode': 'episode_id'} %}

{%- for table, field, fixed_domain in checks %}
select
    '{{ table }}' as omop_table,
    {% if fixed_domain %}'{{ fixed_domain }}'{% else %}l.sdtm_domain || coalesce(' ' || l.derived_from, ''){% endif %} as sdtm_source,
    '{{ field }}' as concept_field,
    count(*) as records,
    count(t.{{ field }}) as records_with_value,
    count(*) filter (where t.{{ field }} <> 0) as mapped,
    round(100.0 * count(*) filter (where t.{{ field }} <> 0) / nullif(count(t.{{ field }}), 0), 1) as pct_mapped
from {{ ref(table) }} as t
{%- if not fixed_domain %}
inner join {{ ref('record_lineage') }} as l on l.omop_table = '{{ table }}' and l.omop_id = t.{{ id_cols[table] }}
{%- endif %}
group by 1, 2, 3
{% if not loop.last %}union all{% endif %}
{%- endfor %}
