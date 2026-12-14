{#
  visit_occurrence_id for a record of `alias` with columns usubjid and visitnum, dated `date_expr`
  (convention C4). Records link on (USUBJID, VISITNUM). One key is not unique in SV (01-711-1143, VISITNUM
  9.2, two unscheduled visits on different dates): there the visit nearest the record date wins.
#}
{% macro visit_lookup(alias, date_expr) -%}
    left join lateral (
        select v.visit_occurrence_id
        from {{ ref('int_visit') }} as v
        where v.usubjid = {{ alias }}.usubjid and v.visitnum = {{ alias }}.visitnum
        order by abs(v.visit_start_date - {{ date_expr }}) nulls last, v.visit_occurrence_id
        limit 1
    ) as {{ alias }}_visit on true
{%- endmacro %}
