-- Cohort definitions <- SUPPDM populations and DM planned arms (3.22). Rules paraphrase the ADaM define.xml.
with defs as (
    select * from (values
        (1, 'ITT', 'Intent to Treat Population', 'Randomised: a planned arm was assigned (SUPPDM ITT = Y).'),
        (2, 'SAFETY', 'Safety Population', 'ITT subjects with a treatment start date (SUPPDM SAFETY = Y).'),
        (3, 'EFFICACY', 'Efficacy Population', 'Safety population subjects with at least one ADAS-Cog and one CIBIC+ record after the baseline visit (VISITNUM > 3) (SUPPDM EFFICACY = Y).'),
        (4, 'COMPLT8', 'Completers of Week 8 Population', 'Subjects with visit 8 (week 8) on or before their end date (SUPPDM COMPLT8 = Y).'),
        (5, 'COMPLT16', 'Completers of Week 16 Population', 'Subjects with visit 10 (week 16) on or before their end date (SUPPDM COMPLT16 = Y).'),
        (6, 'COMPLT24', 'Completers of Week 24 Population', 'Subjects with visit 12 (week 24) on or before their end date (SUPPDM COMPLT24 = Y).'),
        (7, 'Pbo', 'Planned arm: Placebo', 'DM ARMCD = Pbo.'),
        (8, 'Xan_Hi', 'Planned arm: Xanomeline High Dose', 'DM ARMCD = Xan_Hi.'),
        (9, 'Xan_Lo', 'Planned arm: Xanomeline Low Dose', 'DM ARMCD = Xan_Lo.')
    ) as d (cohort_definition_id, code, cohort_definition_name, cohort_definition_description)
)

select * from defs
