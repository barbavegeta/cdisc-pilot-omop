select * from {{ ref('dq_violations') }} where severity = 'error'
