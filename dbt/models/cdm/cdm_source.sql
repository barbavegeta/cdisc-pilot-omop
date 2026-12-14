-- cdm_source <- TS (3.24).
with ts as (
    select tsparmcd, string_agg(tsval, '; ' order by tsseq) as tsval
    from {{ ref('stg_sdtm__ts') }}
    group by tsparmcd
),

final as (
    select
        (select tsval from ts where tsparmcd = 'TITLE') as cdm_source_name,
        'CDISCPILOT01' as cdm_source_abbreviation,
        'cdisc-pilot-omop portfolio build' as cdm_holder,
        concat_ws('. ',
            'CDISC SDTM/ADaM Pilot Project, study CDISCPILOT01 (c) CDISC',
            'Indication: ' || (select tsval from ts where tsparmcd = 'INDIC'),
            (select tsval from ts where tsparmcd = 'TPHASE'),
            (select tsval from ts where tsparmcd = 'TBLIND') || ', randomised: ' || (select tsval from ts where tsparmcd = 'RANDOM'),
            'Treatments: ' || (select tsval from ts where tsparmcd = 'TRT') || ' (' || (select tsval from ts where tsparmcd = 'DOSE') || ' '
                || (select tsval from ts where tsparmcd = 'DOSU') || ', ' || (select tsval from ts where tsparmcd = 'ROUTE') || ') vs '
                || (select tsval from ts where tsparmcd = 'COMPTRT')
        ) as source_description,
        'https://github.com/cdisc-org/sdtm-adam-pilot-project/tree/667511d4b183871d74392ba691c935c38d431d39' as source_documentation_reference,
        'https://github.com/barbavegeta/cdisc-pilot-omop' as cdm_etl_reference,
        date '2024-12-20' as source_release_date,
        current_date as cdm_release_date,
        '5.4' as cdm_version,
        756265 as cdm_version_concept_id,
        (select vocabulary_version from {{ ref('vocabulary') }} where vocabulary_id = 'None') as vocabulary_version
)

{{ cdm_project('cdm_source', 'final', [
    'cdm_source_name', 'cdm_source_abbreviation', 'cdm_holder', 'source_description',
    'source_documentation_reference', 'cdm_etl_reference', 'source_release_date', 'cdm_release_date',
    'cdm_version', 'cdm_version_concept_id', 'vocabulary_version'
]) }}
