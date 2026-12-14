{#
  Select the columns of CDM v5.4 table `table` from relation/CTE `cte`, in official order and type.
  `provided`: the CDM fields `cte` supplies; every other field is a typed NULL. Naming a field the table
  does not have is a compile error, so a typo cannot create a silent extra or missing column.
#}
{% macro cdm_project(table, cte, provided) -%}
    {%- set fields = cdm_v54_fields()[table] -%}
    {%- set names = fields | map(attribute=0) | list -%}
    {%- for p in provided -%}
        {%- if p not in names -%}
            {{ exceptions.raise_compiler_error("cdm_project: '" ~ p ~ "' is not a field of CDM v5.4 table " ~ table) }}
        {%- endif -%}
    {%- endfor -%}
    select
    {%- for f in fields %}
        {% if f[0] in provided -%}
            cast("{{ f[0] }}" as {{ f[1] }}) as "{{ f[0] }}"
        {%- else -%}
            cast(null as {{ f[1] }}) as "{{ f[0] }}"
        {%- endif -%}{{ "," if not loop.last }}
    {%- endfor %}
    from {{ cte }}
{%- endmacro %}

{# An empty CDM table with the official columns and types (tables with no SDTM source). #}
{% macro cdm_empty(table) -%}
    {%- set fields = cdm_v54_fields()[table] -%}
    select
    {%- for f in fields %}
        cast(null as {{ f[1] }}) as "{{ f[0] }}"{{ "," if not loop.last }}
    {%- endfor %}
    where false
{%- endmacro %}
