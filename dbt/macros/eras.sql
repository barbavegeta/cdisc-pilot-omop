{#
  Collapse date ranges of `relation` into eras: rows with equal `keys` whose start is at most `gap` days after the
  latest end so far belong to one era. `relation` needs the columns of `keys`, start_date, end_date and n (records
  counted) and days (exposed days, or 0). Returns keys, start_date, end_date, n, days.
#}
{% macro collapse_eras(relation, keys, gap) -%}
    select {{ keys }}, min(start_date) as start_date, max(end_date) as end_date, sum(n) as n, sum(days) as days
    from (
        select r.*, sum(is_new) over (partition by {{ keys }} order by start_date, end_date rows unbounded preceding) as era
        from (
            select q.*,
                   case when start_date <= max(end_date) over (
                       partition by {{ keys }} order by start_date, end_date
                       rows between unbounded preceding and 1 preceding
                   ) + {{ gap }} then 0 else 1 end as is_new
            from {{ relation }} as q
        ) as r
    ) as s
    group by {{ keys }}, era
{%- endmacro %}
