import { Route, Routes } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { InputPortTab } from '@/components/abstract-data-products/input-port-tab/input-port-tab.tsx';
import { mockExpiringSoonThreshold } from '@/tests/mocks/configurationAccessDurations.ts';
import { mockInputPorts } from '@/tests/mocks/dataProducts.ts';
import { fireEvent, renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';
import { ApplicationPaths } from '@/types/navigation.ts';

describe('InputPortTab', () => {
    it.each([false, true])('shows the access mode column if any Input Port has an access mode: %s', async (visible) => {
        const user = userEvent.setup();
        const [withoutMode] = mockInputPorts;
        const other = {
            ...withoutMode,
            id: 'id-2',
            output_port: { ...withoutMode.output_port, name: 'Other Output Port', description: '' },
            current_request: {
                ...withoutMode.current_request,
                access_mode: visible ? { id: 'mode-1', name: 'Basic', description: '' } : null,
            },
        };
        mockExpiringSoonThreshold();
        renderWithProviders(
            <InputPortTab
                query={{ isFetching: false, isUninitialized: false, isError: false, refetch: () => undefined }}
                inputPorts={[withoutMode, other]}
                canRequestAccess
                canRemoveAccess
                handleCancel={async () => undefined}
                handleRevoke={async () => undefined}
                handleRenew={async () => undefined}
            />,
            { routerProps: {} },
        );

        await user.type(screen.getByPlaceholderText('Filter by name'), withoutMode.output_port.name);
        await waitFor(() => expect(screen.queryByText('Other Output Port')).not.toBeInTheDocument());

        if (visible) {
            expect(screen.getByText('Access mode')).toBeInTheDocument();
        } else {
            expect(screen.queryByText('Access mode')).not.toBeInTheDocument();
        }
    });

    it('invokes onShopForNewData and navigates to Marketplace when access requests are allowed', async () => {
        const user = userEvent.setup();
        const onShopForNewData = vi.fn();
        mockExpiringSoonThreshold();
        renderWithProviders(
            <Routes>
                <Route
                    path="/"
                    element={
                        <InputPortTab
                            query={{
                                isFetching: false,
                                isUninitialized: false,
                                isError: false,
                                refetch: () => undefined,
                            }}
                            inputPorts={[]}
                            canRequestAccess
                            canRemoveAccess={false}
                            handleCancel={async () => undefined}
                            handleRevoke={async () => undefined}
                            handleRenew={async () => undefined}
                            onShopForNewData={onShopForNewData}
                        />
                    }
                />
                <Route path={ApplicationPaths.Marketplace} element={<div>Marketplace page</div>} />
            </Routes>,
            { routerProps: { initialEntries: ['/'] } },
        );

        await user.click(screen.getByText('Shop for new data'));

        expect(onShopForNewData).toHaveBeenCalledTimes(1);
        expect(await screen.findByText('Marketplace page')).toBeInTheDocument();
    });

    it('does not invoke onShopForNewData or navigate when access requests are disallowed', () => {
        const onShopForNewData = vi.fn();
        mockExpiringSoonThreshold();
        renderWithProviders(
            <Routes>
                <Route
                    path="/"
                    element={
                        <InputPortTab
                            query={{
                                isFetching: false,
                                isUninitialized: false,
                                isError: false,
                                refetch: () => undefined,
                            }}
                            inputPorts={[]}
                            canRequestAccess={false}
                            canRemoveAccess={false}
                            handleCancel={async () => undefined}
                            handleRevoke={async () => undefined}
                            handleRenew={async () => undefined}
                            onShopForNewData={onShopForNewData}
                        />
                    }
                />
                <Route path={ApplicationPaths.Marketplace} element={<div>Marketplace page</div>} />
            </Routes>,
            { routerProps: { initialEntries: ['/'] } },
        );

        const link = screen.getByText('Shop for new data').closest('a');
        if (!link) {
            throw new Error('Expected Shop for new data link');
        }
        fireEvent.click(link);

        expect(onShopForNewData).not.toHaveBeenCalled();
        expect(screen.queryByText('Marketplace page')).not.toBeInTheDocument();
    });

    it('navigates to Marketplace when onShopForNewData is omitted', async () => {
        const user = userEvent.setup();
        mockExpiringSoonThreshold();
        renderWithProviders(
            <Routes>
                <Route
                    path="/"
                    element={
                        <InputPortTab
                            query={{
                                isFetching: false,
                                isUninitialized: false,
                                isError: false,
                                refetch: () => undefined,
                            }}
                            inputPorts={[]}
                            canRequestAccess
                            canRemoveAccess={false}
                            handleCancel={async () => undefined}
                            handleRevoke={async () => undefined}
                            handleRenew={async () => undefined}
                        />
                    }
                />
                <Route path={ApplicationPaths.Marketplace} element={<div>Marketplace page</div>} />
            </Routes>,
            { routerProps: { initialEntries: ['/'] } },
        );

        await user.click(screen.getByText('Shop for new data'));

        expect(await screen.findByText('Marketplace page')).toBeInTheDocument();
    });
});
