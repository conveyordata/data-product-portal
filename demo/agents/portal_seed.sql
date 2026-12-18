do $$
declare
    -- DOMAINS
    sales_id uuid;
    marketing_id uuid;
    logistics_id uuid;

    -- DATA PRODUCT TYPES
    source_aligned_type_id uuid;
    aggregated_type_id uuid;
    consumer_aligned_type_id uuid;

    -- USERS
    alice_id uuid;
    bob_id uuid;
    jane_id uuid;
    john_id uuid;
    platform_admins_id uuid;

    -- PLATFORMS
    postgresql_id uuid;
    postgresql_service_id uuid;
    environment_id_dev uuid;
    semantic_model_id uuid;
    osi_sem_model_service_id uuid;

    -- LIFECYLE
    draft uuid;
    ready uuid;

begin
    TRUNCATE TABLE public.input_ports CASCADE;
    TRUNCATE TABLE public.datasets CASCADE;
    TRUNCATE TABLE public.abstract_data_products CASCADE;
    TRUNCATE TABLE public.data_product_types CASCADE;
    TRUNCATE TABLE public.domains CASCADE;
    TRUNCATE TABLE public.tags CASCADE;
    TRUNCATE TABLE public.roles CASCADE;
    TRUNCATE TABLE public.role_assignments_global CASCADE;
    TRUNCATE TABLE public.role_assignments_data_product CASCADE;
    TRUNCATE TABLE public.role_assignments_dataset CASCADE;
    TRUNCATE TABLE public.dataset_curated_queries CASCADE;
    TRUNCATE TABLE public.data_outputs_datasets CASCADE;
    TRUNCATE TABLE public.data_outputs CASCADE;
    TRUNCATE TABLE public.data_output_configurations CASCADE;
    TRUNCATE TABLE public.tags_data_outputs CASCADE;
    TRUNCATE TABLE public.tags_data_products CASCADE;
    TRUNCATE TABLE public.tags_datasets CASCADE;
    TRUNCATE TABLE public.dataset_query_stats_daily CASCADE;
    TRUNCATE TABLE public.data_product_lifecycles CASCADE;

    -- DATA PRODUCT LIFECYLCE
    INSERT INTO data_product_lifecycles (id, name, "value", color, is_default, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Draft', 0, 'grey', true, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO draft;
    INSERT INTO data_product_lifecycles (id, name, "value", color, is_default, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Ready', 1, 'green', false, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO ready;

    -- DOMAINS
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Sales', 'sales', 'Responsible for all activities related to sales, customer relationships, and order management.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO sales_id;
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Marketing', 'marketing', 'Focused on customer outreach, promotions, and analyzing customer behavior to drive sales.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO marketing_id;
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Logistics', 'logistics', 'Manages inventory, warehousing, and the entire order fulfillment and shipping process.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO logistics_id;

    -- DATA PRODUCT TYPES
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'source aligned', 'Data product aligned with a source system', 'INGESTION', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO source_aligned_type_id;
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'aggregated', 'Data product that aggregates data from multiple sources', 'PROCESSING', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO aggregated_type_id;
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'consumer aligned', 'Data product aligned with the needs of a specific consumer', 'REPORTING', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO consumer_aligned_type_id;

    -- USERS
    INSERT INTO public.identities (id, type, external_id, created_on, updated_on) VALUES ('a02d3714-97e3-40d8-92b7-3b018fd1229f', 'user', 'alice.baker@pharma.com', timezone('utc'::text, CURRENT_TIMESTAMP), NULL);
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at, has_seen_tour) VALUES ('alice.baker@pharma.com', 'a02d3714-97e3-40d8-92b7-3b018fd1229f', 'Alice', 'Baker', NULL, false) returning id INTO alice_id;
    INSERT INTO public.identities (id, type, external_id, created_on, updated_on) VALUES ('35f2dd11-3119-4eb3-8f19-01b323131221', 'user', 'bob.johnson@pharma.com', timezone('utc'::text, CURRENT_TIMESTAMP), NULL);
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at, has_seen_tour) VALUES ('bob.johnson@pharma.com', '35f2dd11-3119-4eb3-8f19-01b323131221', 'Bob', 'Johnson', NULL, false) returning id INTO bob_id;
    INSERT INTO public.identities (id, type, external_id, created_on, updated_on) VALUES ('d9f3aae2-391e-46c1-aec6-a7ae1114a7da', 'user', 'jane.researcher@pharma.com', timezone('utc'::text, CURRENT_TIMESTAMP), NULL);
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at, has_seen_tour) VALUES ('jane.researcher@pharma.com', 'd9f3aae2-391e-46c1-aec6-a7ae1114a7da', 'Jane', 'Researcher', NULL, true) returning id INTO jane_id;
    INSERT INTO public.identities (id, type, external_id, created_on, updated_on) VALUES ('b72fca38-17ff-4259-a075-5aaa5973343c', 'user', 'john.scientist@pharma.com', timezone('utc'::text, CURRENT_TIMESTAMP), NULL);
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at, has_seen_tour) VALUES ('john.scientist@pharma.com', 'b72fca38-17ff-4259-a075-5aaa5973343c', 'John', 'Scientist', NULL, true) returning id INTO john_id;
    -- ROLES
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('f80c101c-345c-4d5b-9524-57c55bd12d2d', 'Everyone', 'global', 1, 'This is the role that is used as fallback for users that don''t have another role', ARRAY [102, 104, 105, 108], timezone('utc'::text, CURRENT_TIMESTAMP + INTERVAL '1 seconds'), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('e43b6f7a-e776-49b2-9b51-117d8644d971', 'Owner', 'data_product', 2, 'The owner of a Data Product', ARRAY [301, 302, 304, 305, 306, 307, 308, 309, 310, 311, 313, 314, 315, 316, 317], timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('18e67286-92aa-449a-ba46-ac26eb0de21d', 'Solution Architect', 'data_product', 0, 'The Solution Architect for a Data Product', ARRAY [303, 309, 310, 311, 312, 313, 314, 316], timezone('utc'::text, CURRENT_TIMESTAMP + INTERVAL '1 seconds'), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('9ca3bfdd-2919-4190-a8bb-55e9ee7d70dd', 'Member', 'data_product', 0, 'A regular team member of a Data Product', ARRAY [313, 314, 315], timezone('utc'::text, CURRENT_TIMESTAMP + INTERVAL '2 seconds'), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('5d0c2b7e-3f1a-4e8b-9c6d-2a7f4e1b8c35', 'Owner', 'domain', 2, 'The owner of a Domain', ARRAY [201, 202, 203, 102, 108], timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('9a9d7deb-14d9-4257-a986-7900aa70ef8f', 'Owner', 'dataset', 2, 'The owner of a Dataset', ARRAY [401, 402, 404, 405, 406, 407, 408, 411, 412, 413], timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('2ae1b4e3-5b13-491a-912b-984e2e90b858', 'Solution Architect', 'dataset', 0, 'The Solution Architect for a Dataset', ARRAY [403, 409, 410], timezone('utc'::text, CURRENT_TIMESTAMP + INTERVAL '1 seconds'), NULL, NULL);
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('db8d7a76-c50b-4e95-8549-8da86f48e7c2', 'Member', 'dataset', 0, 'A regular team member of a Dataset', ARRAY [413], timezone('utc'::text, CURRENT_TIMESTAMP + INTERVAL '2 seconds'), NULL, NULL);

    -- PLATFORM ADMINS: members may become admin
    INSERT INTO public.roles (id, name, scope, prototype, description, permissions, created_on, updated_on, deleted_at) VALUES ('00000000-0000-0000-0000-000000000000', 'Admin', 'global', 0, 'Lets its holders become admin for at most one hour', ARRAY [116], timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.identities (id, type, external_id) VALUES (gen_random_uuid(), 'group', 'portal-platform-admins') ON CONFLICT (type, external_id) DO NOTHING;
    SELECT id FROM public.identities WHERE type = 'group' AND external_id = 'portal-platform-admins' INTO platform_admins_id;
    INSERT INTO public.groups (id, display_name) VALUES (platform_admins_id, 'Platform admins') ON CONFLICT (id) DO NOTHING;
    INSERT INTO public.role_assignments_global (id, identity_id, role_id, decision, decided_on) VALUES (gen_random_uuid(), platform_admins_id, '00000000-0000-0000-0000-000000000000', 'APPROVED', timezone('utc'::text, CURRENT_TIMESTAMP));
    INSERT INTO public.group_memberships (group_id, member_identity_id) SELECT platform_admins_id, id FROM public.users WHERE email IN ('jane.researcher@pharma.com', 'john.scientist@pharma.com') ON CONFLICT DO NOTHING;

    -- PLATFORMS
    SELECT id FROM public.platforms WHERE lower(name) = 'postgresql' INTO postgresql_id;
    SELECT id FROM public.platform_services WHERE lower(name) = 'postgresql' INTO postgresql_service_id;
    UPDATE public.platform_service_configs SET "config" = '["dpp_demo"]' WHERE service_id = postgresql_service_id;

    SELECT id FROM public.platforms WHERE lower(name) = 'osi' INTO semantic_model_id;
    SELECT id FROM public.platform_services WHERE lower(name) = 'osi' INTO osi_sem_model_service_id;

    INSERT INTO public.platforms (id, "name") VALUES (gen_random_uuid(), 'Agno');

    -- ENVIRONMENTS
    INSERT INTO public.environments ("name", context, acronym, is_default, created_on, updated_on, deleted_at, position) VALUES ('development', '', 'dev', true, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, 1) returning id INTO environment_id_dev;
    INSERT INTO public.env_platform_service_configs (id, environment_id, platform_id, service_id, "config", created_on, updated_on, deleted_at) VALUES ('daa8e3e8-1485-4eb2-8b4b-575e8d10a570', environment_id_dev, postgresql_id, postgresql_service_id, '[{"identifier":"database", "host": "postgresql-demo", "port": "5432", "admin_user": "postgres", "admin_pwd": "abc123"}]', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- ADMIN ELEVATIONS
    -- Make john.scientist a permanent admin
    INSERT INTO public.admin_elevations (id, user_id)
    SELECT gen_random_uuid(), id FROM public.users WHERE email = 'john.scientist@pharma.com'
    AND NOT EXISTS (SELECT 1 FROM public.admin_elevations WHERE user_id = users.id AND expiry IS NULL AND revoked_at IS NULL);

    -- No data products seeded here — the provisioner creates them via webhooks

end $$;
