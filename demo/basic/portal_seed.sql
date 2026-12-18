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
    aws_id uuid;
    s3_service_id uuid;
    glue_service_id uuid;
    semantic_model_id uuid;
    osi_sem_model_service_id uuid;

    -- DATA PRODUCTS
    sales_crm_customers_dp_id uuid;
    sales_erp_orders_dp_id uuid;
    logistics_wms_shipments_dp_id uuid;

    -- DATASETS
    sales_crm_customers_ds_id uuid;
    sales_erp_orders_ds_id uuid;
    logistics_wms_shipments_ds_id uuid;

    -- DATA OUTPUTS
    sales_crm_customers_do_id uuid;
    sales_erp_orders_do_id uuid;
    logistics_wms_shipments_do_id uuid;

    sales_crm_customers_do_config_id uuid;
    sales_erp_orders_do_config_id uuid;
    logistics_wms_shipments_do_config_id uuid;

    -- OUTPUT PORT DATA MODELS
    sales_crm_customers_schema_id uuid;
    sales_erp_orders_schema_id uuid;
    logistics_wms_shipments_schema_id uuid;

    -- DATA QUALITY
    sales_crm_customers_dq_id uuid;
    sales_erp_orders_dq_id uuid;
    logistics_wms_shipments_dq_id uuid;

    -- LIFECYLE
    draft uuid;
    ready uuid;

    -- OUTPUT PORT ACCESS_TYPES
    restricted_access_type_id uuid;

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
    TRUNCATE TABLE public.output_port_schema_objects CASCADE;
    TRUNCATE TABLE public.output_port_data_quality_summaries CASCADE;
    TRUNCATE TABLE public.data_product_lifecycles CASCADE;

    -- DATA PRODUCT LIFECYLCE
    INSERT INTO data_product_lifecycles (id, name, "value", color, is_default, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Draft', 0, 'grey', true, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO draft;
    INSERT INTO data_product_lifecycles (id, name, "value", color, is_default, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Ready', 1, 'green', false, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO ready;

    SELECT id INTO restricted_access_type_id FROM public.output_port_access_types WHERE name = 'Restricted';

    -- DOMAINS
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Sales', 'sales', 'Responsible for all activities related to sales, customer relationships, and order management.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO sales_id;
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Marketing', 'marketing', 'Focused on customer outreach, promotions, and analyzing customer behavior to drive sales.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO marketing_id;
    INSERT INTO public.domains (id, "name", namespace, description, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Logistics', 'logistics', 'Manages inventory, warehousing, and the entire order fulfillment and shipping process.', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO logistics_id;

    -- DATA PRODUCT TYPES
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'source aligned', 'Data product aligned with a source system', 'INGESTION', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO source_aligned_type_id;
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'aggregated', 'Data product that aggregates data from multiple sources', 'PROCESSING', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO aggregated_type_id;
    INSERT INTO public.data_product_types (id, "name", description, icon_key, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'consumer aligned', 'Data product aligned with the needs of a specific consumer', 'REPORTING', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO consumer_aligned_type_id;

    -- USERS
    INSERT INTO public.identities (id, type, external_id) VALUES ('a02d3714-97e3-40d8-92b7-3b018fd1229f', 'user', 'alice.baker@pharma.com') ON CONFLICT (type, external_id) DO NOTHING;
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at) VALUES ('alice.baker@pharma.com', 'a02d3714-97e3-40d8-92b7-3b018fd1229f', 'Alice', 'Baker', NULL) ON CONFLICT (email) DO NOTHING returning id INTO alice_id;
    INSERT INTO public.identities (id, type, external_id) VALUES ('35f2dd11-3119-4eb3-8f19-01b323131221', 'user', 'bob.johnson@pharma.com') ON CONFLICT (type, external_id) DO NOTHING;
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at) VALUES ('bob.johnson@pharma.com', '35f2dd11-3119-4eb3-8f19-01b323131221', 'Bob', 'Johnson', NULL) ON CONFLICT (email) DO NOTHING returning id INTO bob_id;
    INSERT INTO public.identities (id, type, external_id) VALUES ('d9f3aae2-391e-46c1-aec6-a7ae1114a7da', 'user', 'jane.researcher@pharma.com') ON CONFLICT (type, external_id) DO NOTHING;
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at) VALUES ('jane.researcher@pharma.com', 'd9f3aae2-391e-46c1-aec6-a7ae1114a7da', 'Jane', 'Researcher', NULL) ON CONFLICT (email) DO NOTHING returning id INTO jane_id;
    INSERT INTO public.identities (id, type, external_id) VALUES ('b72fca38-17ff-4259-a075-5aaa5973343c', 'user', 'john.scientist@pharma.com') ON CONFLICT (type, external_id) DO NOTHING;
    INSERT INTO public.users (email, id, first_name, last_name, deleted_at, has_seen_tour) VALUES ('john.scientist@pharma.com', 'b72fca38-17ff-4259-a075-5aaa5973343c', 'John', 'Scientist', NULL, True) ON CONFLICT (email) DO NOTHING returning id INTO john_id;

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

    SELECT id FROM public.platforms WHERE name = 'AWS' INTO aws_id;
    SELECT id FROM public.platform_services WHERE platform_id = aws_id AND name = 'S3' INTO s3_service_id;
    SELECT id FROM public.platform_services WHERE platform_id = aws_id AND name = 'Glue' INTO glue_service_id;
    UPDATE public.platform_service_configs SET "config" = '["datalake","ingress","egress"]' WHERE service_id = s3_service_id;
    UPDATE public.platform_service_configs SET "config" = '["clean","master"]' WHERE service_id = glue_service_id;

    -- ENVIRONMENTS
    INSERT INTO public.environments ("name", context, acronym, is_default, created_on, updated_on, deleted_at, position) VALUES ('development', '', 'dev', true, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, 1) returning id INTO environment_id_dev;
    INSERT INTO public.env_platform_service_configs (id, environment_id, platform_id, service_id, "config", created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), environment_id_dev, aws_id, (SELECT id FROM public.platform_services WHERE platform_id = aws_id AND lower(name) = 'parameterstore'), '[]', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.env_platform_service_configs (id, environment_id, platform_id, service_id, "config", created_on, updated_on, deleted_at) VALUES ('daa8e3e8-1485-4eb2-8b4b-575e8d10a570', environment_id_dev, postgresql_id, postgresql_service_id, '[{"identifier":"database", "host": "data-product-portal-postgresql-demo", "port": "5432", "admin_user": "postgres", "admin_pwd": "abc123"}]', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- ADMIN ELEVATIONS
    -- Make john.scientist a permanent admin
    INSERT INTO public.admin_elevations (id, user_id)
    SELECT gen_random_uuid(), id FROM public.users WHERE email = 'john.scientist@pharma.com'
    AND NOT EXISTS (SELECT 1 FROM public.admin_elevations WHERE user_id = users.id AND expiry IS NULL AND revoked_at IS NULL);

    -- DATA PRODUCTS
    INSERT INTO public.abstract_data_products (id, "name", namespace, description, domain_id, abstract_data_product_type, status, finalizers, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Sales CRM Customers', 'sales-crm-customers', 'Provides a clean, trusted view of customer account information, sourced directly from our CRM.', sales_id, 'data_products', 'active', '{}', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO sales_crm_customers_dp_id;
    INSERT INTO public.data_products (id, about, type_id, lifecycle_id) VALUES (sales_crm_customers_dp_id, '<h3>Value Proposition</h3>
<p>This data product establishes a single source of truth for customer identities. By unifying fragmented CRM records, it enables consistent personalization, improved customer relationship management, and highly targeted marketing efforts across all business units.<br></p>

<h3>User Consumption Mode</h3>
<p><strong>Analytical & Operational:</strong> Optimized for both high-performance operational lookups and comprehensive historical trend analysis.<br></p>

<h3>Recommended Use Cases</h3>
<p><ul>
  <li><strong>Marketing:</strong> Segmentation for email campaigns and loyalty programs.</li>
  <li><strong>Support:</strong> Providing agents with a 360-degree view of customer history.</li>
  <li><strong>Data Science:</strong> Building churn prediction and lifetime value models.</li>
</ul></p>

<h3>Terms of Use</h3>
<p><strong>Usage:</strong> Approved for all internal analytics, marketing automation, and customer support workflows.</p>
<p><strong>Limitations:</strong> Not authorized for external regulatory reporting. Handing of PII must strictly adhere to the corporate GDPR compliance framework.</p>', source_aligned_type_id, ready);

    INSERT INTO public.abstract_data_products (id, "name", namespace, description, domain_id, abstract_data_product_type, status, finalizers, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Sales ERP Orders', 'sales-erp-orders', 'Provides real-time order data from our ERP system.', sales_id, 'data_products', 'active', '{}', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO sales_erp_orders_dp_id;
    INSERT INTO public.data_products (id, about, type_id, lifecycle_id) VALUES (sales_erp_orders_dp_id, '<h3>Value Proposition</h3>
<p>Provides immediate visibility into sales transactions as they happen. This real-time feed empowers leadership with instant revenue recognition and allows supply chain teams to react quickly to shifting demand patterns.<br></p>

<h3>User Consumption Mode</h3>
<p><strong>Operational & Streaming:</strong> Designed for near real-time monitoring and triggering automated downstream fulfillment workflows.<br></p>

<h3>Recommended Use Cases</h3>
<p><ul>
  <li><strong>Finance:</strong> Real-time revenue tracking and daily sales performance monitoring.</li>
  <li><strong>Operations:</strong> Identifying and prioritizing urgent order fulfillment.</li>
  <li><strong>Sales:</strong> Automated calculation of daily sales commissions.</li>
</ul></p>

<h3>Terms of Use</h3>
<p><strong>Usage:</strong> Approved for internal financial planning, operational monitoring, and sales performance tracking.</p>
<p><strong>Limitations:</strong> This is a real-time feed and may include pending transactions. It is not the master record for audited financial statements. Historical corrections can occur within a 24-hour window.</p>', source_aligned_type_id, ready);

    INSERT INTO public.abstract_data_products (id, "name", namespace, description, domain_id, abstract_data_product_type, status, finalizers, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), 'Logistics WMS Shipments', 'logistics-wms-shipments', 'Tracks order shipment and delivery status from the warehouse.', logistics_id, 'data_products', 'active', '{}', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL) returning id INTO logistics_wms_shipments_dp_id;
    INSERT INTO public.data_products (id, about, type_id, lifecycle_id) VALUES (logistics_wms_shipments_dp_id, '<h3>Value Proposition</h3>
<p>Optimizes the "last mile" of the supply chain by providing granular, end-to-end tracking of every package. It reduces operational overhead by automating status updates and proactively identifying potential delivery delays.<br></p>

<h3>User Consumption Mode</h3>
<p><strong>Operational:</strong> Refreshed hourly to support active logistics coordination and customer-facing notification systems.<br></p>

<h3>Recommended Use Cases</h3>
<p><ul>
  <li><strong>Customer Experience:</strong> Powering real-time delivery estimation updates for customers.</li>
  <li><strong>Logistics:</strong> Evaluating carrier performance and reliability metrics.</li>
  <li><strong>Security:</strong> Rapid investigation and resolution of lost or delayed package claims.</li>
</ul></p>

<h3>Terms of Use</h3>
<p><strong>Usage:</strong> Approved for logistics optimization, carrier management, and customer service inquiry resolution.</p>
<p><strong>Limitations:</strong> Data accuracy is dependent on third-party carrier scan events. Not suitable as sole evidence in legal delivery disputes without secondary carrier documentation.</p>', source_aligned_type_id, ready);

    INSERT INTO public.role_assignments_data_product (id, data_product_id, identity_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_crm_customers_dp_id, john_id, 'e43b6f7a-e776-49b2-9b51-117d8644d971', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.role_assignments_data_product (id, data_product_id, identity_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_erp_orders_dp_id, john_id, 'e43b6f7a-e776-49b2-9b51-117d8644d971', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.role_assignments_data_product (id, data_product_id, identity_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), logistics_wms_shipments_dp_id, john_id, 'e43b6f7a-e776-49b2-9b51-117d8644d971', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- DATA OUTPUT CONFIGURATIONS
    SELECT gen_random_uuid() INTO sales_crm_customers_do_config_id;
    INSERT INTO public.data_output_configurations (id, configuration_type) VALUES (sales_crm_customers_do_config_id, 'PostgreSQLTechnicalAssetConfiguration');
    INSERT INTO public.postgresql_technical_asset_configurations (id, "database", "schema", "table", access_granularity, created_on, updated_on, deleted_at) VALUES (sales_crm_customers_do_config_id, 'dpp_demo', 'sales_crm_customers', '*', 'schema', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    SELECT gen_random_uuid() INTO sales_erp_orders_do_config_id;
    INSERT INTO public.data_output_configurations (id, configuration_type) VALUES (sales_erp_orders_do_config_id, 'PostgreSQLTechnicalAssetConfiguration');
    INSERT INTO public.postgresql_technical_asset_configurations (id, "database", "schema", "table", access_granularity, created_on, updated_on, deleted_at) VALUES (sales_erp_orders_do_config_id, 'dpp_demo', 'sales_erp_orders', '*', 'schema', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    SELECT gen_random_uuid() INTO logistics_wms_shipments_do_config_id;
    INSERT INTO public.data_output_configurations (id, configuration_type) VALUES (logistics_wms_shipments_do_config_id, 'PostgreSQLTechnicalAssetConfiguration');
    INSERT INTO public.postgresql_technical_asset_configurations (id, "database", "schema", "table", access_granularity, created_on, updated_on, deleted_at) VALUES (logistics_wms_shipments_do_config_id, 'dpp_demo', 'logistics_wms_shipments', '*', 'schema', timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- DATA OUTPUTS
    INSERT INTO public.data_outputs (id, namespace, name, description, status, platform_id, service_id, owner_id, configuration, configuration_id, created_on, updated_on, deleted_at, "technical_mapping") VALUES (gen_random_uuid(), 'sales-crm-customers', 'Sales CRM Customers', 'Customer account information', 'ACTIVE', postgresql_id, postgresql_service_id, sales_crm_customers_dp_id, NULL, sales_crm_customers_do_config_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, 'default') returning id INTO sales_crm_customers_do_id;
    INSERT INTO public.data_outputs (id, namespace, name, description, status, platform_id, service_id, owner_id, configuration, configuration_id, created_on, updated_on, deleted_at, "technical_mapping") VALUES (gen_random_uuid(), 'sales-erp-orders', 'Sales ERP Orders', 'Order data', 'ACTIVE', postgresql_id, postgresql_service_id, sales_erp_orders_dp_id, NULL, sales_erp_orders_do_config_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, 'default') returning id INTO sales_erp_orders_do_id;
    INSERT INTO public.data_outputs (id, namespace, name, description, status, platform_id, service_id, owner_id, configuration, configuration_id, created_on, updated_on, deleted_at, "technical_mapping") VALUES (gen_random_uuid(), 'logistics-wms-shipments', 'Logistics WMS Shipments', 'Shipment and delivery status', 'ACTIVE', postgresql_id, postgresql_service_id, logistics_wms_shipments_dp_id, NULL, logistics_wms_shipments_do_config_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, 'default') returning id INTO logistics_wms_shipments_do_id;

    -- DATASETS
    INSERT INTO public.datasets (id, namespace, data_product_id, "name", description, about, status, access_function, access_type_id, created_on, updated_on, deleted_at, lifecycle_id) VALUES (gen_random_uuid(), 'customers', sales_crm_customers_dp_id, 'Customers', 'Customer account information from the CRM', '<p><strong>Version:</strong> 1.0.0 &nbsp;|&nbsp; <strong>Freshness:</strong> Daily (Morning sync)</p><p>This dataset contains curated customer information from the Sales CRM, providing a single source of truth for customer identity and contact details.</p><br><h3>How to Use</h3><p>Use this dataset to enrich sales data with customer demographic information or for marketing campaign targeting. Join with the <code>Orders</code> dataset on <code>customer_id</code>.</p>', 'ACTIVE', 'RESTRICTED', restricted_access_type_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, ready) returning id INTO sales_crm_customers_ds_id;
    INSERT INTO public.datasets (id, namespace, data_product_id, "name", description, about, status, access_function, access_type_id, created_on, updated_on, deleted_at, lifecycle_id) VALUES (gen_random_uuid(), 'orders', sales_erp_orders_dp_id, 'Orders', 'Order data from the ERP system', '<p><strong>Version:</strong> 1.1.0 &nbsp;|&nbsp; <strong>Freshness:</strong> Real-time (near real-time via ERP hooks)</p><p>Provides detailed transaction history for all sales orders processed through the ERP system.</p><br><h3>How to Use</h3><p>This dataset is the primary source for revenue analysis and order volume tracking. It can be joined with <code>Customers</code> for customer-level insights or <code>Shipments</code> for fulfillment tracking.</p>', 'ACTIVE', 'RESTRICTED', restricted_access_type_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, ready) returning id INTO sales_erp_orders_ds_id;
    INSERT INTO public.datasets (id, namespace, data_product_id, "name", description, about, status, access_function, access_type_id, created_on, updated_on, deleted_at, lifecycle_id) VALUES (gen_random_uuid(), 'shipments', logistics_wms_shipments_dp_id, 'Shipments', 'Shipment and delivery status from the WMS', '<p><strong>Version:</strong> 1.0.2 &nbsp;|&nbsp; <strong>Freshness:</strong> Hourly updates</p><p>Tracks the fulfillment lifecycle of orders, from warehouse dispatch to final delivery status.</p><br><h3>How to Use</h3><p>Utilize this data to monitor delivery times, identify shipping bottlenecks, and calculate order fulfillment rates. Join with <code>Orders</code> on <code>order_ref</code>.</p>', 'ACTIVE', 'RESTRICTED', restricted_access_type_id, timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL, ready) returning id INTO logistics_wms_shipments_ds_id;

    UPDATE public.datasets SET
        data_product_access_duration_type = (SELECT access_duration_type FROM public.access_durations WHERE abstract_data_product_type = 'data_products' AND is_default),
        exploration_access_duration_type = (SELECT access_duration_type FROM public.access_durations WHERE abstract_data_product_type = 'explorations' AND is_default);

    INSERT INTO public.role_assignments_dataset (id, dataset_id, data_product_id, user_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_crm_customers_ds_id, (SELECT data_product_id FROM public.datasets WHERE id = sales_crm_customers_ds_id), john_id, '9a9d7deb-14d9-4257-a986-7900aa70ef8f', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.role_assignments_dataset (id, dataset_id, data_product_id, user_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_erp_orders_ds_id, (SELECT data_product_id FROM public.datasets WHERE id = sales_erp_orders_ds_id), john_id, '9a9d7deb-14d9-4257-a986-7900aa70ef8f', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.role_assignments_dataset (id, dataset_id, data_product_id, user_id, role_id, decision, requested_by_id, requested_on, decided_by_id, decided_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), logistics_wms_shipments_ds_id, (SELECT data_product_id FROM public.datasets WHERE id = logistics_wms_shipments_ds_id), john_id, '9a9d7deb-14d9-4257-a986-7900aa70ef8f', 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- DATA OUTPUTS - DATASETS
    INSERT INTO public.data_outputs_datasets (id, data_output_id, dataset_id, status, requested_by_id, requested_on, approved_by_id, approved_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_crm_customers_do_id, sales_crm_customers_ds_id, 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.data_outputs_datasets (id, data_output_id, dataset_id, status, requested_by_id, requested_on, approved_by_id, approved_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), sales_erp_orders_do_id, sales_erp_orders_ds_id, 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);
    INSERT INTO public.data_outputs_datasets (id, data_output_id, dataset_id, status, requested_by_id, requested_on, approved_by_id, approved_on, created_on, updated_on, deleted_at) VALUES (gen_random_uuid(), logistics_wms_shipments_do_id, logistics_wms_shipments_ds_id, 'APPROVED', john_id, timezone('utc'::text, CURRENT_TIMESTAMP), john_id, timezone('utc'::text, CURRENT_TIMESTAMP), timezone('utc'::text, CURRENT_TIMESTAMP), NULL, NULL);

    -- ------------------------------------------------------------------------------------------------
    -- START of Insert output port data models
    -- ------------------------------------------------------------------------------------------------

    -- Sales CRM Customers data model
    INSERT INTO public.output_port_schema_objects (id, output_port_id, name, logical_type, physical_type, physical_name, description, position) VALUES (gen_random_uuid(), sales_crm_customers_ds_id, 'customers', 'object', 'table', 'sales_crm_customers.customers', 'One row per customer account, keyed on the CRM identifier.', 0) returning id INTO sales_crm_customers_schema_id;

    INSERT INTO public.output_port_schema_properties (id, schema_object_id, name, business_name, logical_type, physical_type, description, required, "unique", primary_key, partitioned, primary_key_position, examples, position) VALUES
        (gen_random_uuid(), sales_crm_customers_schema_id, 'id', 'Customer Identifier', 'integer', 'integer', 'Unique identifier for the customer.', true, true, true, false, 1, '[1001, 1002]', 0),
        (gen_random_uuid(), sales_crm_customers_schema_id, 'first_name', 'First Name', 'string', 'varchar(50)', 'Customer''s first name.', true, false, false, false, NULL, '["Ada", "Grace"]', 1),
        (gen_random_uuid(), sales_crm_customers_schema_id, 'last_name', 'Last Name', 'string', 'varchar(50)', 'Customer''s last name.', true, false, false, false, NULL, '["Lovelace", "Hopper"]', 2),
        (gen_random_uuid(), sales_crm_customers_schema_id, 'email', 'Email Address', 'string', 'varchar(100)', 'Primary contact email address.', true, true, false, false, NULL, '["ada.lovelace@example.com"]', 3),
        (gen_random_uuid(), sales_crm_customers_schema_id, 'signup_date', 'Signup Date', 'timestamp', 'timestamp', 'Timestamp when the customer registered.', false, false, false, false, NULL, '["2026-01-14T09:30:00Z"]', 4);

    -- Sales ERP Orders data model
    INSERT INTO public.output_port_schema_objects (id, output_port_id, name, logical_type, physical_type, physical_name, description, position) VALUES (gen_random_uuid(), sales_erp_orders_ds_id, 'orders', 'object', 'table', 'sales_erp_orders.orders', 'One row per sales order, partitioned on the order date.', 0) returning id INTO sales_erp_orders_schema_id;

    INSERT INTO public.output_port_schema_properties (id, schema_object_id, name, business_name, logical_type, physical_type, description, required, "unique", primary_key, partitioned, partition_key_position, primary_key_position, examples, position) VALUES
        (gen_random_uuid(), sales_erp_orders_schema_id, 'order_id', 'Order Identifier', 'integer', 'integer', 'Unique identifier for the order.', true, true, true, false, NULL, 1, '[500123, 500124]', 0),
        (gen_random_uuid(), sales_erp_orders_schema_id, 'customer_id', 'Customer Identifier', 'integer', 'integer', 'Reference to the customer who placed the order. Joins to Customers on id.', true, false, false, false, NULL, NULL, '[1001]', 1),
        (gen_random_uuid(), sales_erp_orders_schema_id, 'order_date', 'Order Date', 'timestamp', 'timestamp', 'Timestamp of order placement.', true, false, false, true, 1, NULL, '["2026-02-03T14:05:00Z"]', 2),
        (gen_random_uuid(), sales_erp_orders_schema_id, 'total_amount', 'Order Value', 'number', 'decimal(10,2)', 'Total monetary value of the order.', true, false, false, false, NULL, NULL, '[129.99]', 3);

    -- Logistics WMS Shipments data model
    INSERT INTO public.output_port_schema_objects (id, output_port_id, name, logical_type, physical_type, physical_name, description, position) VALUES (gen_random_uuid(), logistics_wms_shipments_ds_id, 'shipments', 'object', 'table', 'logistics_wms_shipments.shipments', 'One row per shipment, tracking an order from dispatch to delivery.', 0) returning id INTO logistics_wms_shipments_schema_id;

    INSERT INTO public.output_port_schema_properties (id, schema_object_id, name, business_name, logical_type, physical_type, description, required, "unique", primary_key, partitioned, primary_key_position, examples, position) VALUES
        (gen_random_uuid(), logistics_wms_shipments_schema_id, 'shipment_id', 'Shipment Identifier', 'integer', 'integer', 'Unique identifier for the shipment record.', true, true, true, false, 1, '[900045, 900046]', 0),
        (gen_random_uuid(), logistics_wms_shipments_schema_id, 'order_ref', 'Order Reference', 'integer', 'integer', 'Reference to the corresponding ERP order. Joins to Orders on order_id.', true, false, false, false, NULL, '[500123]', 1),
        (gen_random_uuid(), logistics_wms_shipments_schema_id, 'shipped_date', 'Shipped Date', 'timestamp', 'timestamp', 'Timestamp when the package left the warehouse.', false, false, false, false, NULL, '["2026-02-04T08:15:00Z"]', 2),
        (gen_random_uuid(), logistics_wms_shipments_schema_id, 'delivery_status', 'Delivery Status', 'string', 'varchar(20)', 'Current status of the delivery.', true, false, false, false, NULL, '["Delivered", "In Transit"]', 3);

    -- ------------------------------------------------------------------------------------------------
    -- END of Insert output port data models
    -- ------------------------------------------------------------------------------------------------

    -- ------------------------------------------------------------------------------------------------
    -- START of Insert output port data quality summaries
    -- ------------------------------------------------------------------------------------------------

    -- Sales CRM Customers: a clean nightly scan
    INSERT INTO public.output_port_data_quality_summaries (id, output_port_id, details_url, description, created_at, overall_status, assets_with_checks, assets_with_issues, dimensions) VALUES (gen_random_uuid(), sales_crm_customers_ds_id, 'https://ci.example.com/data-quality/runs/1042', 'Nightly scan completed, all checks passed.', CURRENT_TIMESTAMP - INTERVAL '4 hours', 'success', 1, 0, '{"completeness": "success", "uniqueness": "success", "validity": "success"}') returning id INTO sales_crm_customers_dq_id;
    INSERT INTO public.data_quality_technical_assets (name, status, data_quality_summary_id) VALUES ('customers', 'success', sales_crm_customers_dq_id);

    -- Sales ERP Orders: freshness lagging behind the SLA, so the badge shows a warning
    INSERT INTO public.output_port_data_quality_summaries (id, output_port_id, details_url, description, created_at, overall_status, assets_with_checks, assets_with_issues, dimensions) VALUES (gen_random_uuid(), sales_erp_orders_ds_id, 'https://ci.example.com/data-quality/runs/1043', 'Nightly scan completed, order_date is lagging behind the 6 hour freshness SLA.', CURRENT_TIMESTAMP - INTERVAL '3 hours', 'warning', 1, 1, '{"completeness": "success", "timeliness": "warning", "validity": "success"}') returning id INTO sales_erp_orders_dq_id;
    INSERT INTO public.data_quality_technical_assets (name, status, data_quality_summary_id) VALUES ('orders', 'warning', sales_erp_orders_dq_id);

    -- Logistics WMS Shipments: a clean nightly scan
    INSERT INTO public.output_port_data_quality_summaries (id, output_port_id, details_url, description, created_at, overall_status, assets_with_checks, assets_with_issues, dimensions) VALUES (gen_random_uuid(), logistics_wms_shipments_ds_id, 'https://ci.example.com/data-quality/runs/1044', 'Nightly scan completed, all checks passed.', CURRENT_TIMESTAMP - INTERVAL '2 hours', 'success', 1, 0, '{"completeness": "success", "timeliness": "success", "validity": "success"}') returning id INTO logistics_wms_shipments_dq_id;
    INSERT INTO public.data_quality_technical_assets (name, status, data_quality_summary_id) VALUES ('shipments', 'success', logistics_wms_shipments_dq_id);

    -- ------------------------------------------------------------------------------------------------
    -- END of Insert output port data quality summaries
    -- ------------------------------------------------------------------------------------------------

    -- ------------------------------------------------------------------------------------------------
    -- START of Insert dynamic dataset query stats
    -- ------------------------------------------------------------------------------------------------

    -- Sales CRM Customers usage
    INSERT INTO public.dataset_query_stats_daily (date, dataset_id, consumer_data_product_id, query_count)
    SELECT gs::date, sales_crm_customers_ds_id, sales_erp_orders_dp_id, 15
    FROM generate_series((CURRENT_DATE - INTERVAL '3 months')::date, CURRENT_DATE - 1, INTERVAL '1 day') AS gs
    WHERE EXTRACT(ISODOW FROM gs) BETWEEN 1 AND 5;

    -- Sales ERP Orders usage
    INSERT INTO public.dataset_query_stats_daily (date, dataset_id, consumer_data_product_id, query_count)
    SELECT gs::date, sales_erp_orders_ds_id, logistics_wms_shipments_dp_id, 8
    FROM generate_series((CURRENT_DATE - INTERVAL '3 months')::date, CURRENT_DATE - 1, INTERVAL '1 day') AS gs;

    -- Logistics WMS Shipments usage
    INSERT INTO public.dataset_query_stats_daily (date, dataset_id, consumer_data_product_id, query_count)
    SELECT gs::date, logistics_wms_shipments_ds_id, sales_crm_customers_dp_id, 5
    FROM generate_series((CURRENT_DATE - INTERVAL '3 months')::date, CURRENT_DATE - 1, INTERVAL '1 day') AS gs
    WHERE EXTRACT(ISODOW FROM gs) = 1;

    -- ------------------------------------------------------------------------------------------------
    -- END of Insert dynamic dataset query stats
    -- ------------------------------------------------------------------------------------------------

    -- DATASET CURATED QUERIES
    INSERT INTO public.dataset_curated_queries (output_port_id, title, description, query_text, sort_order)
    VALUES (
        sales_crm_customers_ds_id,
        'Active Customers',
        'Retrieve a list of active customers with their contact details.',
        'SELECT customer_id, name, email, phone
         FROM customers
         WHERE status = ''ACTIVE''
         ORDER BY name ASC;',
        0
    );

    INSERT INTO public.data_product_environments (data_product_id, environment_id, creation_date)
    VALUES
        (sales_crm_customers_dp_id, environment_id_dev, timezone('utc'::text, CURRENT_TIMESTAMP)),
        (sales_erp_orders_dp_id, environment_id_dev, timezone('utc'::text, CURRENT_TIMESTAMP)),
        (logistics_wms_shipments_dp_id, environment_id_dev, timezone('utc'::text, CURRENT_TIMESTAMP));

    INSERT INTO public.postgresql_environment_configurations (configuration_id, environment_id, engine_version, size, storage_gb, instance_name)
    SELECT t.configuration_id, dpe.environment_id,
        CASE WHEN e.acronym = 'prd' THEN '16' ELSE '17' END,
        CASE WHEN e.acronym = 'prd' THEN 'medium' ELSE 'small' END,
        CASE WHEN e.acronym = 'prd' THEN 50 ELSE 20 END,
        replace(p."schema", '_', '-') || CASE WHEN e.acronym = 'prd' THEN '' ELSE '-' || e.acronym END
    FROM public.data_outputs t
    JOIN public.postgresql_technical_asset_configurations p ON p.id = t.configuration_id
    JOIN public.data_product_environments dpe ON dpe.data_product_id = t.owner_id
    JOIN public.environments e ON e.id = dpe.environment_id
    WHERE t.configuration_id IN (sales_crm_customers_do_config_id, sales_erp_orders_do_config_id, logistics_wms_shipments_do_config_id);

end $$;
