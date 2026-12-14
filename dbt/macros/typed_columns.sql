{#
  `cols`: ordered [name, type] pairs; `values`: name -> SQL expression. Emits every column of `cols` in order,
  cast to its type, NULL where `values` has no entry. Used where several sources feed one table, so each
  source states only what it supplies. An unknown key in `values` is a compile error.
#}
{% macro typed_columns(cols, values) -%}
    {%- set names = cols | map(attribute=0) | list -%}
    {%- for k in values -%}
        {%- if k not in names -%}
            {{ exceptions.raise_compiler_error("typed_columns: unknown column '" ~ k ~ "'") }}
        {%- endif -%}
    {%- endfor -%}
    {%- for c in cols -%}
        cast({{ values[c[0]] if c[0] in values else 'null' }} as {{ c[1] }}) as {{ c[0] }}{{ ",\n    " if not loop.last }}
    {%- endfor -%}
{%- endmacro %}

{# Lineage columns every multi-source intermediate model carries (convention C3). #}
{% macro lineage_cols() -%}
    {{ return([
        ["lin_domain", "text"], ["lin_seq_var", "text"], ["lin_seq", "numeric"], ["lin_derived_from", "text"],
        ["lin_start_dtc", "text"], ["lin_end_dtc", "text"], ["lin_dtc", "text"]
    ]) }}
{%- endmacro %}
