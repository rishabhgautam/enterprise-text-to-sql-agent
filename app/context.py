SCHEMA = """PostgreSQL table: public.interactions
interaction_id integer (one row per interaction)
interaction_date date
region text (North, South, East, West)
channel text (Call, Chat, Retail)
handle_time_minutes numeric
satisfaction_score integer (1-5)
resolved boolean
KPI definitions:
AHT = AVG(handle_time_minutes), minutes.
Volume = COUNT(*).
Resolution rate (%) = 100.0 * AVG(CASE WHEN resolved THEN 1 ELSE 0 END).
CSAT here means average satisfaction_score, not a survey percentage.
Use only this table and these columns. Data covers 2025.
"""
