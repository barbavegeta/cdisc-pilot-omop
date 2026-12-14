-- Convention C2 on literal inputs: partial starts take the earliest day, partial ends the latest.
with cases (dtc, exp_start, exp_end, exp_partial) as (
    values
        ('2013', date '2013-01-01', date '2013-12-31', true),
        ('2013-02', date '2013-02-01', date '2013-02-28', true),
        ('2012-02', date '2012-02-01', date '2012-02-29', true),
        ('2013-12', date '2013-12-01', date '2013-12-31', true),
        ('2013-06-11', date '2013-06-11', date '2013-06-11', false),
        ('2014-07-02T11:45', date '2014-07-02', date '2014-07-02', false)
)
select * from cases
where {{ dtc_start('dtc') }} is distinct from exp_start
   or {{ dtc_end('dtc') }} is distinct from exp_end
   or {{ dtc_is_partial('dtc') }} is distinct from exp_partial
   or ({{ dtc_timestamp('dtc') }} is null) = (length(dtc) = 16)
