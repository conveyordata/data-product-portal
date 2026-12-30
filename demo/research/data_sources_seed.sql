-- sqlfluff:dialect:bigquery
CREATE SCHEMA IF NOT EXISTS project_hours;
CREATE SCHEMA IF NOT EXISTS research_grants;
CREATE SCHEMA IF NOT EXISTS purchases;
CREATE SCHEMA IF NOT EXISTS employees;
CREATE SCHEMA IF NOT EXISTS publications;
CREATE SCHEMA IF NOT EXISTS lab_equipment;

CREATE OR REPLACE TABLE research_grants.grants AS
SELECT
    project_id,
    project_name,
    funder,
    amount_eur
FROM UNNEST([
    STRUCT('P01' AS project_id, 'Sleep and recovery' AS project_name, 'National Science Fund' AS funder, 420000 AS amount_eur),
    ('P02', 'Clean water sensors', 'European Union', 1250000),
    ('P03', 'Healthy ageing', 'Health Foundation', 310000),
    ('P04', 'Smart prosthetics', 'European Union', 890000),
    ('P05', 'Food allergies', 'National Science Fund', 180000),
    ('P06', 'Climate and cities', 'Regional Government', 540000)
]);

CREATE OR REPLACE TABLE project_hours.timesheets AS
SELECT
    month,
    CONCAT('E', LPAD(CAST(employee AS STRING), 2, '0')) AS employee_id,
    project_id,
    monthly_hours + MOD(employee * 7 + EXTRACT(MONTH FROM month) * 5, 20) AS hours
FROM
    UNNEST([
        STRUCT('P01' AS project_id, 3 AS team, 90 AS monthly_hours),
        ('P02', 5, 100),
        ('P03', 5, 110),
        ('P04', 4, 95),
        ('P05', 4, 105),
        ('P06', 3, 80)
    ])
CROSS JOIN UNNEST(GENERATE_ARRAY(1, team)) AS employee
CROSS JOIN UNNEST(GENERATE_DATE_ARRAY('2026-01-01', '2026-12-01', INTERVAL 1 MONTH)) AS month;

CREATE OR REPLACE TABLE project_hours.researchers AS
SELECT
    employee_id,
    department,
    job_title
FROM UNNEST([
    STRUCT('E01' AS employee_id, 'Neuroscience' AS department, 'Professor' AS job_title),
    ('E02', 'Engineering', 'Postdoc'),
    ('E03', 'Engineering', 'PhD student'),
    ('E04', 'Biology', 'PhD student'),
    ('E05', 'Biology', 'Lab technician')
]);

CREATE OR REPLACE TABLE research_grants.funders AS
SELECT
    funder,
    funder_type,
    report_every_months
FROM UNNEST([
    STRUCT('National Science Fund' AS funder, 'Public' AS funder_type, 12 AS report_every_months),
    ('European Union', 'Public', 18),
    ('Health Foundation', 'Private', 6),
    ('Regional Government', 'Public', 12)
]);

CREATE OR REPLACE TABLE purchases.orders AS
SELECT
    order_id,
    project_id,
    supplier,
    amount_eur
FROM UNNEST([
    STRUCT('O01' AS order_id, 'P01' AS project_id, 'Sleep Sensors Ltd' AS supplier, 12400 AS amount_eur),
    ('O02', 'P02', 'Water Lab Supplies', 38900),
    ('O03', 'P04', 'Printed Parts Co', 21750),
    ('O04', 'P05', 'Water Lab Supplies', 5300)
]);

CREATE OR REPLACE TABLE employees.salaries AS
SELECT
    employee_id,
    gross_monthly_eur,
    valid_from
FROM UNNEST([
    STRUCT('E01' AS employee_id, 7200 AS gross_monthly_eur, DATE '2026-01-01' AS valid_from),
    ('E02', 4600, DATE '2026-01-01'),
    ('E03', 2900, DATE '2026-01-01'),
    ('E04', 2900, DATE '2026-01-01'),
    ('E05', 3400, DATE '2026-01-01')
]);

CREATE OR REPLACE TABLE employees.contracts AS
SELECT
    employee_id,
    started_on,
    percentage
FROM UNNEST([
    STRUCT('E01' AS employee_id, DATE '2014-09-01' AS started_on, 100 AS percentage),
    ('E02', DATE '2023-02-01', 100),
    ('E03', DATE '2024-10-01', 100),
    ('E04', DATE '2025-10-01', 100),
    ('E05', DATE '2019-03-01', 80)
]);

CREATE OR REPLACE TABLE publications.papers AS
SELECT
    doi,
    project_id,
    title,
    published_on
FROM UNNEST([
    STRUCT('demo/001' AS doi, 'P01' AS project_id, 'Sleep after night shifts' AS title, DATE '2026-03-12' AS published_on),
    ('demo/002', 'P02', 'A cheap sensor for clean water', DATE '2026-05-20'),
    ('demo/003', 'P04', 'A lighter prosthetic hand', DATE '2026-09-08')
]);

CREATE OR REPLACE TABLE lab_equipment.bookings AS
SELECT
    booking_id,
    device,
    project_id,
    hours
FROM UNNEST([
    STRUCT('B01' AS booking_id, 'Electron microscope' AS device, 'P02' AS project_id, 6 AS hours),
    ('B02', '3D printer', 'P04', 14),
    ('B03', 'Sleep lab', 'P01', 48)
]);

CREATE SCHEMA IF NOT EXISTS research_insights;

CREATE OR REPLACE TABLE project_hours.department_hours AS
SELECT
    t.month,
    r.department,
    SUM(t.hours) AS hours
FROM project_hours.timesheets AS t
INNER JOIN project_hours.researchers AS r ON t.employee_id = r.employee_id
GROUP BY t.month, r.department;

CREATE OR REPLACE TABLE research_grants.payments AS
SELECT
    payment_id,
    project_id,
    paid_on,
    amount_eur
FROM UNNEST([
    STRUCT('G01' AS payment_id, 'P01' AS project_id, DATE '2026-02-15' AS paid_on, 140000 AS amount_eur),
    ('G02', 'P02', DATE '2026-03-01', 500000),
    ('G03', 'P03', DATE '2026-03-20', 155000),
    ('G04', 'P04', DATE '2026-04-10', 445000),
    ('G05', 'P05', DATE '2026-05-05', 90000),
    ('G06', 'P06', DATE '2026-06-15', 180000),
    ('G07', 'P02', DATE '2026-09-01', 375000)
]);

CREATE OR REPLACE TABLE research_grants.applications AS
SELECT
    application_id,
    funder,
    sent_on,
    requested_eur,
    result
FROM UNNEST([
    STRUCT(
        'A01' AS application_id, 'European Union' AS funder, DATE '2025-04-01' AS sent_on,
        1250000 AS requested_eur, 'Awarded' AS result
    ),
    ('A02', 'National Science Fund', DATE '2025-05-12', 420000, 'Awarded'),
    ('A03', 'Health Foundation', DATE '2025-06-03', 310000, 'Awarded'),
    ('A04', 'European Union', DATE '2025-06-20', 890000, 'Awarded'),
    ('A05', 'National Science Fund', DATE '2025-09-01', 180000, 'Awarded'),
    ('A06', 'Regional Government', DATE '2025-09-15', 540000, 'Awarded'),
    ('A07', 'Health Foundation', DATE '2025-10-02', 260000, 'Rejected'),
    ('A08', 'National Science Fund', DATE '2025-11-18', 350000, 'Waiting')
]);

CREATE OR REPLACE TABLE employees.headcount AS
SELECT
    r.department,
    COUNT(*) AS employees
FROM project_hours.researchers AS r
INNER JOIN employees.contracts AS c ON r.employee_id = c.employee_id
GROUP BY r.department;

CREATE OR REPLACE TABLE publications.citations AS
SELECT
    doi,
    year,
    citations
FROM UNNEST([
    STRUCT('demo/001' AS doi, 2026 AS year, 14 AS citations),
    ('demo/002', 2026, 9),
    ('demo/003', 2026, 0)
]);

CREATE OR REPLACE TABLE research_insights.project_figures AS
SELECT
    g.project_id,
    (
        SELECT SUM(t.hours) FROM project_hours.timesheets AS t
        WHERE t.project_id = g.project_id
    ) AS hours,
    (
        SELECT COALESCE(SUM(o.amount_eur), 0) FROM purchases.orders AS o
        WHERE o.project_id = g.project_id)
        AS purchases_eur,
    (
        SELECT COUNT(*) FROM publications.papers AS p
        WHERE p.project_id = g.project_id
    ) AS papers
FROM research_grants.grants AS g;
