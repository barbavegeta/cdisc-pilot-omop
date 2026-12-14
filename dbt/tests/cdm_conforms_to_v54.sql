-- Every CDM, vocabulary and results table has exactly the CDM v5.4 columns, in order, with the official type
-- (vocabulary views keep Athena's text in place of varchar(n)).
-- It reads information_schema, so every checked model is declared here: the test runs after all of them.
-- depends_on: {{ ref('care_site') }}
-- depends_on: {{ ref('cdm_source') }}
-- depends_on: {{ ref('cohort') }}
-- depends_on: {{ ref('cohort_definition') }}
-- depends_on: {{ ref('concept') }}
-- depends_on: {{ ref('concept_ancestor') }}
-- depends_on: {{ ref('concept_class') }}
-- depends_on: {{ ref('concept_relationship') }}
-- depends_on: {{ ref('concept_synonym') }}
-- depends_on: {{ ref('condition_era') }}
-- depends_on: {{ ref('condition_occurrence') }}
-- depends_on: {{ ref('cost') }}
-- depends_on: {{ ref('death') }}
-- depends_on: {{ ref('device_exposure') }}
-- depends_on: {{ ref('domain') }}
-- depends_on: {{ ref('dose_era') }}
-- depends_on: {{ ref('drug_era') }}
-- depends_on: {{ ref('drug_exposure') }}
-- depends_on: {{ ref('drug_strength') }}
-- depends_on: {{ ref('episode') }}
-- depends_on: {{ ref('episode_event') }}
-- depends_on: {{ ref('fact_relationship') }}
-- depends_on: {{ ref('location') }}
-- depends_on: {{ ref('measurement') }}
-- depends_on: {{ ref('metadata') }}
-- depends_on: {{ ref('note') }}
-- depends_on: {{ ref('note_nlp') }}
-- depends_on: {{ ref('observation') }}
-- depends_on: {{ ref('observation_period') }}
-- depends_on: {{ ref('payer_plan_period') }}
-- depends_on: {{ ref('person') }}
-- depends_on: {{ ref('procedure_occurrence') }}
-- depends_on: {{ ref('provider') }}
-- depends_on: {{ ref('relationship') }}
-- depends_on: {{ ref('source_to_concept_map') }}
-- depends_on: {{ ref('specimen') }}
-- depends_on: {{ ref('visit_detail') }}
-- depends_on: {{ ref('visit_occurrence') }}
-- depends_on: {{ ref('vocabulary') }}
{%- set fields = cdm_v54_fields() %}
with expected as (
    {%- for table, cols in fields.items() %}
    {%- for c in cols %}
    select '{{ table }}' as table_name, {{ loop.index }} as ordinal, '{{ c[0] }}' as column_name, '{{ c[1] }}' as pg_type
    {{ "union all" if not (loop.last and loop.revindex == 1) }}
    {%- endfor %}
    {{ "union all" if not loop.last }}
    {%- endfor %}
),

actual as (
    select c.table_name, c.ordinal_position as ordinal, c.column_name,
           case
               when c.data_type = 'character varying' then 'varchar(' || c.character_maximum_length || ')'
               when c.data_type = 'timestamp without time zone' then 'timestamp'
               else c.data_type
           end as pg_type,
           c.table_schema
    from information_schema.columns as c
    where c.table_schema in ('{{ target.schema }}', 'cdm', 'results')
      and c.table_name in ({% for t in fields %}'{{ t }}'{{ "," if not loop.last }}{% endfor %})
      and c.table_schema in ('cdm', 'results')
)

select coalesce(e.table_name, a.table_name) as table_name, e.column_name as expected_column, a.column_name as actual_column,
       e.pg_type as expected_type, a.pg_type as actual_type
from expected as e
full join actual as a on a.table_name = e.table_name and a.ordinal = e.ordinal
where e.column_name is distinct from a.column_name
   or (e.pg_type is distinct from a.pg_type
       and not (e.table_name in ('concept', 'vocabulary', 'domain', 'concept_class', 'relationship',
                                 'concept_relationship', 'concept_synonym', 'concept_ancestor', 'drug_strength')
                and a.pg_type = 'text'))
