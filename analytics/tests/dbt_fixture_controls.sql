{% if var('fixture', false) %}
with observed as (
    select source_row, line_type, exact_match_ordinal, customer_id is null as missing_customer
    from {{ ref('int_exact_matches') }}
), expected(source_row, line_type, exact_match_ordinal, missing_customer) as (
    values (1,'sale',1,false), (2,'sale',2,false), (3,'return',1,false),
           (4,'positive_cancellation',1,false), (5,'sale',1,true),
           (6,'missing_invoice_or_date',1,false)
)
select * from expected except select * from observed
{% else %}
select 1 where false
{% endif %}
