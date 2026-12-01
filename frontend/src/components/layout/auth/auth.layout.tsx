import { usePostHog } from '@posthog/react';
import { Button, Result } from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from 'react-oidc-context';
import { useSelector } from 'react-redux';
import { Outlet, useLocation, useNavigate } from 'react-router';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { AppConfig } from '@/config/app-config.ts';
import { useAppDispatch } from '@/store';
import { selectAuthState, setCredentials } from '@/store/api/services/auth-slice.ts';
import { useLazyGetCurrentUserQuery } from '@/store/api/services/generated/usersApi.ts';

const isOidcEnabled = AppConfig.isOidcEnabled();
const oidcCognitoParams = AppConfig.getOidcCognitoLogoutParams();

export const AuthLayout = () => {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const [isDeactivated, setIsDeactivated] = useState(false);
    const navigate = useNavigate();
    const location = useLocation();
    const dispatch = useAppDispatch();

    const [getCurrentUser] = useLazyGetCurrentUserQuery();
    const { isAuthenticated, isLoading, signinRedirect, events, activeNavigator, signoutRedirect, signinSilent } =
        useAuth();
    const { isLoading: isSettingUserCredentialsInStore, user } = useSelector(selectAuthState);

    const redirectToSignIn = useCallback(async () => {
        const originalPath = location.pathname + location.search + location.hash;
        sessionStorage.setItem('redirectAfterLogin', originalPath);
        await signinRedirect();
    }, [location, signinRedirect]);

    const handleAuthorizeUser = useCallback(async () => {
        try {
            const authorizedUser = await getCurrentUser().unwrap();
            if (authorizedUser) {
                dispatch(setCredentials({ user: authorizedUser }));
            }
        } catch (e) {
            if ((e as { status?: unknown }).status === 403) {
                setIsDeactivated(true);
                return;
            }
            console.error('Failed to authorize user', e);
        }
    }, [getCurrentUser, dispatch]);

    useEffect(() => {
        if (isOidcEnabled && !isLoading) {
            if (isAuthenticated) {
                handleAuthorizeUser().then(() => {
                    const redirectPath = sessionStorage.getItem('redirectAfterLogin');
                    sessionStorage.removeItem('redirectAfterLogin');
                    if (redirectPath) {
                        navigate(redirectPath);
                    }
                });
            } else {
                redirectToSignIn().catch((e) => {
                    console.error('Failed to sign in', e);
                });
            }
        }
    }, [handleAuthorizeUser, isAuthenticated, isLoading, navigate, redirectToSignIn]);

    useEffect(() => {
        if (!isOidcEnabled && !user) {
            handleAuthorizeUser();
        }
    }, [handleAuthorizeUser, user]);

    useEffect(() => {
        const removeUserLoaded = events.addUserLoaded(async () => {
            try {
                await handleAuthorizeUser();
            } catch (_e) {
                await signoutRedirect({
                    extraQueryParams: {
                        ...oidcCognitoParams,
                    },
                });
            }
        });

        const removeAccessTokenExpiring = events.addAccessTokenExpiring(async () => {
            await signinSilent({
                extraQueryParams: {
                    ...oidcCognitoParams,
                },
            });
        });

        const removeAccessTokenExpired = events.addAccessTokenExpired(async () => {
            await signoutRedirect({
                extraQueryParams: {
                    ...oidcCognitoParams,
                },
            });
        });

        const removeUserUnloaded = events.addUserUnloaded(() => {
            posthog.reset();
        });

        return () => {
            removeUserLoaded();
            removeAccessTokenExpiring();
            removeAccessTokenExpired();
            removeUserUnloaded();
        };
    }, [events, handleAuthorizeUser, signinSilent, signoutRedirect, posthog]);

    const userId = user?.id;
    useEffect(() => {
        if (isSettingUserCredentialsInStore) {
            return;
        }
        if (userId) {
            posthog.identify(userId);
        } else {
            // user not logged in properly
            posthog.reset();
        }
    }, [isSettingUserCredentialsInStore, userId, posthog]);

    if (isDeactivated) {
        return (
            <Result
                status="403"
                title={t('Your account is deactivated')}
                subTitle={t('Contact a Portal admin to get access again.')}
                extra={
                    isOidcEnabled && (
                        <Button
                            type="primary"
                            onClick={() => signoutRedirect({ extraQueryParams: { ...oidcCognitoParams } })}
                        >
                            {t('Sign out')}
                        </Button>
                    )
                }
            />
        );
    }

    if (activeNavigator) {
        switch (activeNavigator) {
            case 'signinRedirect':
            case 'signoutRedirect':
            case 'signoutSilent':
                return <LoadingSpinner />;
            case 'signinSilent':
                return <Outlet />;
        }
    }

    if (isLoading || isSettingUserCredentialsInStore) {
        return <LoadingSpinner />;
    }
    if (!isOidcEnabled || isAuthenticated) {
        return <Outlet />;
    }
    return null;
};
