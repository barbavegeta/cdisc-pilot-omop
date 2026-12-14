select check_name, severity, omop_table, sdtm_source, count(*) as records, count(distinct person_id) as persons
from {{ ref('dq_violations') }}
group by 1, 2, 3, 4
