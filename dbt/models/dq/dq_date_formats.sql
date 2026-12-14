-- SDTM date strings of a shape the date macros do not handle (expected: none).
{%- set cols = [('ae','aestdtc'),('ae','aeendtc'),('mh','mhstdtc'),('mh','mhdtc'),('cm','cmstdtc'),('cm','cmendtc'),
    ('ex','exstdtc'),('ex','exendtc'),('lb','lbdtc'),('vs','vsdtc'),('qs','qsdtc'),('sc','scdtc'),('ds','dsstdtc'),
    ('sv','svstdtc'),('sv','svendtc'),('se','sestdtc'),('se','seendtc'),('dm','rfstdtc'),('dm','rfpendtc'),('dm','dthdtc')] %}
{%- for ds, col in cols %}
select '{{ ds | upper }}' as sdtm_domain, '{{ col | upper }}' as variable, {{ col }} as value, count(*) as records
from {{ ref('stg_sdtm__' ~ ds) }}
where {{ col }} is not null and {{ col }} !~ '^\d{4}(-\d{2}(-\d{2}(T\d{2}:\d{2}(:\d{2})?)?)?)?$'
group by 1, 2, 3
{% if not loop.last %}union all{% endif %}
{%- endfor %}
