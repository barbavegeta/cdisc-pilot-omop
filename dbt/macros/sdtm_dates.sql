{#
  ISO 8601 dates as SDTM stores them (--DTC): 'YYYY', 'YYYY-MM', 'YYYY-MM-DD' or 'YYYY-MM-DDThh:mm'.
  Convention C2 (decision D3): a partial start date takes the earliest possible day, a partial end or death
  date the latest. dq_date_formats lists any value of another shape; these macros return NULL for it.
#}

{% macro dtc_date(col) -%}
    (case when {{ col }} ~ '^\d{4}-\d{2}-\d{2}' then substr({{ col }}, 1, 10)::date end)
{%- endmacro %}

{% macro dtc_timestamp(col) -%}
    (case when {{ col }} ~ '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}'
          then to_timestamp(substr({{ col }}, 1, 16), 'YYYY-MM-DD"T"HH24:MI')::timestamp end)
{%- endmacro %}

{% macro dtc_start(col) -%}
    (case
        when {{ col }} ~ '^\d{4}-\d{2}-\d{2}' then substr({{ col }}, 1, 10)::date
        when {{ col }} ~ '^\d{4}-\d{2}$' then make_date(substr({{ col }}, 1, 4)::int, substr({{ col }}, 6, 2)::int, 1)
        when {{ col }} ~ '^\d{4}$' then make_date({{ col }}::int, 1, 1)
    end)
{%- endmacro %}

{% macro dtc_end(col) -%}
    (case
        when {{ col }} ~ '^\d{4}-\d{2}-\d{2}' then substr({{ col }}, 1, 10)::date
        when {{ col }} ~ '^\d{4}-\d{2}$'
            then (make_date(substr({{ col }}, 1, 4)::int, substr({{ col }}, 6, 2)::int, 1) + interval '1 month - 1 day')::date
        when {{ col }} ~ '^\d{4}$' then make_date({{ col }}::int, 12, 31)
    end)
{%- endmacro %}

{% macro dtc_is_partial(col) -%}
    ({{ col }} is not null and {{ col }} !~ '^\d{4}-\d{2}-\d{2}')
{%- endmacro %}
