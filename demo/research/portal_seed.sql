INSERT INTO identities (id, type, external_id) VALUES
('00000000-0000-0000-0000-00000000000a', 'user', 'Portal.Admin@example.com'),
('00000000-0000-0000-0000-00000000000b', 'user', 'Julie.Janssens@example.com'),
('00000000-0000-0000-0000-00000000000c', 'user', 'Kris.Maes@example.com'),
('00000000-0000-0000-0000-00000000000d', 'user', 'An.Claes@example.com'),
('00000000-0000-0000-0000-00000000000e', 'user', 'Tom.Willems@example.com');

INSERT INTO users (id, email, first_name, last_name, has_seen_tour) VALUES
('00000000-0000-0000-0000-00000000000a', 'Portal.Admin@example.com', 'Portal', 'Admin', TRUE),
('00000000-0000-0000-0000-00000000000b', 'Julie.Janssens@example.com', 'Julie', 'Janssens', TRUE),
('00000000-0000-0000-0000-00000000000c', 'Kris.Maes@example.com', 'Kris', 'Maes', TRUE),
('00000000-0000-0000-0000-00000000000d', 'An.Claes@example.com', 'An', 'Claes', TRUE),
('00000000-0000-0000-0000-00000000000e', 'Tom.Willems@example.com', 'Tom', 'Willems', TRUE);

INSERT INTO admin_elevations (id, user_id) VALUES
(gen_random_uuid(), '00000000-0000-0000-0000-00000000000a');

INSERT INTO domains (id, name, namespace, description) VALUES
(gen_random_uuid(), 'Finance', 'finance', 'Grants, hours and purchases'),
(gen_random_uuid(), 'People', 'people', 'Employees and salaries'),
(gen_random_uuid(), 'Research', 'research', 'Publications, equipment and research reporting');

INSERT INTO data_product_types (id, name, description, icon_key) VALUES
(
    gen_random_uuid(),
    'Source-aligned',
    'Data from one source system, cleaned and documented.',
    'INGESTION'
),
(
    gen_random_uuid(),
    'Consumer-aligned',
    'Combines data from other products to answer a question.',
    'ANALYTICS'
);

INSERT INTO environments (id, name, acronym, context, is_default, is_global) VALUES
(gen_random_uuid(), 'Production', 'prd', '', TRUE, TRUE);

INSERT INTO data_product_lifecycles (id, name, value, color, is_default) VALUES
(gen_random_uuid(), 'Ready', 1, 'green', FALSE);

INSERT INTO tags (id, value) VALUES
(gen_random_uuid(), 'Personal data'),
(gen_random_uuid(), 'Open data');
