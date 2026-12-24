export enum PosthogEvents {
    PATHNAME_CHANGED = 'pathname_changed',
    PATHNAME_CHANGED_HOMEPAGE = 'pathname_changed_homepage',
    PATHNAME_CHANGED_DATA_PRODUCTS = 'pathname_changed_data_products',
    PATHNAME_CHANGED_MARKETPLACE = 'pathname_changed_marketplace',
    PATHNAME_CHANGED_EXPLORER = 'pathname_changed_explorer',
    PATHNAME_CHANGED_PEOPLE = 'pathname_changed_people',
    PATHNAME_CHANGED_AUDIT_LOGS = 'pathname_changed_audit_logs',
    PATHNAME_CHANGED_SETTINGS = 'pathname_changed_settings',

    HOMEPAGE_DATA_PRODUCTS_TAB_CLICKED = 'homepage_data_products_tab_clicked',
    HOMEPAGE_DATASETS_TAB_CLICKED = 'homepage_datasets_tab_clicked',

    REQUESTS_TAB_CLICKED = 'requests_tab_clicked',
    REQUESTS_ACCEPT = 'requests_accept',
    REQUESTS_REJECT = 'requests_reject',

    MARKETPLACE_SEARCHED_DATA_PRODUCT = 'marketplace_searched_data_product',
    MARKETPLACE_DATASET_TAB_CLICKED = 'marketplace_dataset_tab_clicked',
    MARKETPLACE_FILTER_USED = 'marketplace_filter_used',

    DATA_PRODUCTS_TAB_CLICKED = 'data_products_tab_clicked',
    DATA_PRODUCTS_FILTER_USED = 'data_products_filter_used',
    DATA_PRODUCTS_PLATFORM_ACCESS = 'data_products_platform_access',
    CREATE_DATA_PRODUCT_STARTED = 'create_data_product_started',
    CREATE_DATA_PRODUCT_COMPLETED = 'create_data_product_completed',

    DATA_PRODUCT_TOUR_STARTED = 'data_product_tour_started',
    DATA_PRODUCT_TOUR_FINISHED = 'data_product_tour_finished',
    DATA_PRODUCT_TOUR_CLOSED = 'data_product_tour_closed',

    CART_DATA_PRODUCT_OR_EXPLORATION_CHOICE = 'cart_data_product_or_exploration_choice',
    CART_EXISTING_OR_NEW_CHOICE = 'cart_existing_or_new_choice',

    CART_CHECKOUT_COMPLETED_EXISTING_DATA_PRODUCT = 'cart_checkout_completed_existing_data_product',
    CART_CHECKOUT_COMPLETED_NEW_DATA_PRODUCT = 'cart_checkout_completed_new_data_product',
    CART_CHECKOUT_COMPLETED_EXISTING_EXPLORATION = 'cart_checkout_completed_existing_exploration',
    CART_CHECKOUT_COMPLETED_NEW_EXPLORATION = 'cart_checkout_completed_new_exploration',
    CART_CHECKOUT_COMPLETED_IDENTITY = 'cart_checkout_completed_identity',

    OUTPUT_PORT_TAB = 'output_port_tab',
    OUTPUT_PORT_DATA_MODEL_TABLE = 'output_port_data_model_table',
    OUTPUT_PORT_DATA_MODEL_LOADED = 'output_port_data_model_loaded',

    ADMIN_PRIVILEGES_GRANTED = 'admin_privileges_granted',
    ADMIN_PRIVILEGES_REVOKED = 'admin_privileges_revoked',
}
