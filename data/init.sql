CREATE TABLE public.interactions (
 interaction_id integer PRIMARY KEY,
 interaction_date date NOT NULL,
 region text NOT NULL,
 channel text NOT NULL,
 handle_time_minutes numeric(5,2) NOT NULL,
 satisfaction_score integer NOT NULL,
 resolved boolean NOT NULL
);
SELECT setseed(0.42);
INSERT INTO public.interactions
SELECT i, DATE '2025-01-01' + (i % 365),
 (ARRAY['North','South','East','West'])[1+(i%4)],
 (ARRAY['Call','Chat','Retail'])[1+(i%3)],
 round((3+random()*12)::numeric,2),
 1+floor(random()*5)::integer, random() < 0.8
FROM generate_series(1,10000) AS i;
CREATE ROLE analytics_reader LOGIN PASSWORD 'local_reader_demo';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO analytics_reader;
GRANT SELECT ON public.interactions TO analytics_reader;
ALTER ROLE analytics_reader SET default_transaction_read_only = on;
ALTER ROLE analytics_reader SET statement_timeout = '5s';
