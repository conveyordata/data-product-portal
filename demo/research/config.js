const config = (() => ({
    API_BASE_URL: window.location.origin,
    OIDC_ENABLED: false,
    OIDC_CLIENT_ID: '',
    OIDC_CLIENT_SECRET: '',
    OIDC_AUTHORITY: '',
    OIDC_REDIRECT_URI: '',
    OIDC_POST_LOGOUT_REDIRECT_URI: '',
    POSTHOG_KEY: '',
    POSTHOG_HOST: '',
    POSTHOG_ENABLED: false,
}))();
