-- Convention C3 (and D3): every OMOP row with its SDTM keys and the original SDTM date strings it was built
-- from, so each row traces to its source record and every completed (imputed) date can be identified.
{%- set sources = [
    ('condition_occurrence', 'condition_occurrence_id', 'int_condition_occurrence'),
    ('procedure_occurrence', 'procedure_occurrence_id', 'int_procedure_occurrence'),
    ('observation', 'observation_id', 'int_observation'),
    ('measurement', 'measurement_id', 'int_measurement'),
    ('drug_exposure', 'drug_exposure_id', 'int_drug_exposure'),
    ('episode', 'episode_id', 'int_episode'),
    ('death', 'person_id', 'int_death')
] %}

with rows as (
    {%- for table, id_col, model in sources %}
    select '{{ table }}' as omop_table, {{ id_col }}::bigint as omop_id, usubjid, lin_domain as sdtm_domain,
           lin_seq_var as seq_variable, lin_seq as seq, lin_derived_from as derived_from,
           lin_start_dtc as start_dtc, lin_end_dtc as end_dtc, lin_dtc as dtc
    from {{ ref(model) }}
    union all
    {%- endfor %}
    select 'person', person_id, usubjid, 'DM', null, null, null, null, null, rfstdtc
    from {{ ref('int_person') }}
    union all
    select 'visit_occurrence', visit_occurrence_id, usubjid, 'SV', 'VISITNUM', visitnum, null, svstdtc, svendtc, null
    from {{ ref('int_visit') }}
)

select
    *,
    {{ dtc_is_partial('start_dtc') }} as start_imputed,
    {{ dtc_is_partial('end_dtc') }} as end_imputed
from rows
