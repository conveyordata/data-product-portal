import { StyleProvider } from '@ant-design/cssinjs';
import { configureStore } from '@reduxjs/toolkit';
import { setupListeners } from '@reduxjs/toolkit/query';
import { type RenderOptions, render } from '@testing-library/react';
import { NuqsTestingAdapter } from 'nuqs/adapters/testing';
import type { ReactElement, ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { Provider } from 'react-redux';
import { MemoryRouter, type MemoryRouterProps } from 'react-router';
import { FeedbackBridge } from '@/components/feedback/feedback-bridge.component.tsx';
import { BreadcrumbProvider } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import '@/store/api/services/apiTags.ts';
import authSlice, { setCredentials } from '@/store/api/services/auth-slice.ts';
import { api as generatedApiSlice } from '@/store/api/services/generated/completeServiceApi.ts';
import type { User } from '@/store/api/services/generated/usersApi.ts';
import cartSlice, {
    addOutputPortToCart,
    type DataProductChoiceOptions,
    setCartExplorationChoices,
} from '@/store/features/cart/cart-slice.ts';
import wizardSlice from '@/store/features/wizard/wizard-slice.ts';
import i18n from './i18n';

type TestStorePreloadedState = {
    cart?: { DatasetIds: string[]; accessModeId?: string; dataProductTypeChoice?: DataProductChoiceOptions | null };
};

export function createTestStore() {
    const store = configureStore({
        reducer: {
            auth: authSlice,
            cart: cartSlice,
            wizard: wizardSlice,
            [generatedApiSlice.reducerPath]: generatedApiSlice.reducer,
        },
        middleware: (getDefaultMiddleware) => getDefaultMiddleware().concat(generatedApiSlice.middleware),
    });
    setupListeners(store.dispatch);
    return store;
}

type RenderWithProvidersOptions = Omit<RenderOptions, 'wrapper'> & {
    routerProps?: MemoryRouterProps;
    currentUser?: User;
    preloadedState?: TestStorePreloadedState;
};

export function renderWithProviders(ui: ReactElement, options?: RenderWithProvidersOptions) {
    const { routerProps, currentUser, preloadedState, ...renderOptions } = options ?? {};

    const store = createTestStore();
    if (currentUser) {
        store.dispatch(setCredentials({ user: currentUser }));
    }
    if (preloadedState?.cart?.DatasetIds) {
        for (const datasetId of preloadedState.cart.DatasetIds) {
            store.dispatch(
                addOutputPortToCart({ outputPortId: datasetId, accessModeId: preloadedState.cart.accessModeId }),
            );
        }
    }
    if (preloadedState?.cart?.dataProductTypeChoice) {
        store.dispatch(
            setCartExplorationChoices({
                dataProductTypeChoice: preloadedState.cart.dataProductTypeChoice,
                existingOrNewChoice: null,
            }),
        );
    }

    // biome-ignore lint/correctness/noComponentHookFactories: closes over a per-test store, see https://redux.js.org/usage/writing-tests#setting-up-a-reusable-test-render-function
    const Wrapper = ({ children }: { children: ReactNode }) => {
        return (
            <StyleProvider mock="server">
                <Provider store={store}>
                    <I18nextProvider i18n={i18n}>
                        <FeedbackBridge />
                        <BreadcrumbProvider>
                            <NuqsTestingAdapter hasMemory={true}>
                                {routerProps ? <MemoryRouter {...routerProps}>{children}</MemoryRouter> : children}
                            </NuqsTestingAdapter>
                        </BreadcrumbProvider>
                    </I18nextProvider>
                </Provider>
            </StyleProvider>
        );
    };

    return render(ui, { wrapper: Wrapper, ...renderOptions });
}

export { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
export { default as userEvent } from '@testing-library/user-event';
