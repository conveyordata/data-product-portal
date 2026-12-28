import { Menu, type MenuProps } from 'antd';
import { delay, HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { useAdminMenuItem } from '@/components/layout/navbar/user-menu/use-admin-menu-item.tsx';
import { useCheckAccessQuery, useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';

const BECOME = 'Gain temporary admin privileges';
const REVOKE = 'Remove admin privileges';
const HIDDEN = 'hidden';

type MenuItem = Required<MenuProps>['items'][number];

function AdminMenuItem() {
    const item = useAdminMenuItem();
    const access = useCheckAccessQuery({ action: AuthorizationAction.GLOBAL__BECOME_ADMIN });
    const admin = useGetAdminElevationQuery();
    if (!access.isSuccess || !admin.isSuccess) return null;
    return <Label item={item} />;
}

function AdminMenuItemOnceEligibilityIsKnown() {
    const item = useAdminMenuItem();
    const access = useCheckAccessQuery({ action: AuthorizationAction.GLOBAL__BECOME_ADMIN });
    if (!access.isSuccess) return null;
    return <Label item={item} />;
}

function AdminMenuItemOnceAdminIsKnown() {
    const item = useAdminMenuItem();
    const admin = useGetAdminElevationQuery();
    if (!admin.isSuccess) return null;
    return <Label item={item} />;
}

function Label({ item }: { item: MenuItem }) {
    return item ? <Menu items={[item]} /> : <span>{HIDDEN}</span>;
}

function mockAdmin({ allowed, elevation }: { allowed: boolean; elevation: ElevationStatus }) {
    server.use(
        http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed })),
        http.get('*/api/v2/authz/admin', () =>
            HttpResponse.json({
                elevation,
                expiry: elevation === ElevationStatus.Temporary ? '2099-01-01T00:00:00Z' : null,
            }),
        ),
    );
}

describe('useAdminMenuItem', () => {
    it.each([
        { allowed: true, expected: BECOME },
        { allowed: false, expected: HIDDEN },
    ])('offers to become admin only when the user may ($allowed)', async ({ allowed, expected }) => {
        mockAdmin({ allowed, elevation: ElevationStatus.None });

        renderWithProviders(<AdminMenuItem />);

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });

    it.each([
        { elevation: ElevationStatus.Temporary, expected: REVOKE },
        { elevation: ElevationStatus.Permanent, expected: HIDDEN },
    ])('lets a temporary admin revoke, but not a permanent one ($elevation)', async ({ elevation, expected }) => {
        mockAdmin({ allowed: false, elevation });

        renderWithProviders(<AdminMenuItem />);

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });

    it('lets a temporary admin revoke when the eligibility check fails', async () => {
        mockAdmin({ allowed: false, elevation: ElevationStatus.Temporary });
        server.use(http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({}, { status: 500 })));

        renderWithProviders(<AdminMenuItemOnceAdminIsKnown />);

        expect(await screen.findByText(REVOKE)).toBeInTheDocument();
    });

    it('offers nothing until it knows whether the user is admin', async () => {
        server.use(
            http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed: true })),
            http.get('*/api/v2/authz/admin', async () => {
                await delay('infinite');
                return HttpResponse.json({});
            }),
        );

        renderWithProviders(<AdminMenuItemOnceEligibilityIsKnown />);

        expect(await screen.findByText(HIDDEN)).toBeInTheDocument();
    });

    it('disables the item while the request to become admin runs', async () => {
        let posts = 0;
        mockAdmin({ allowed: true, elevation: ElevationStatus.None });
        server.use(
            http.post('*/api/v2/authz/admin', async () => {
                posts++;
                await delay('infinite');
                return HttpResponse.json({});
            }),
        );

        renderWithProviders(<AdminMenuItem />);
        await userEvent.click(await screen.findByText(BECOME));
        await waitFor(() => expect(posts).toBe(1));
        await userEvent.click(screen.getByText(BECOME));

        expect(screen.getByText(BECOME).closest('li')).toHaveAttribute('aria-disabled', 'true');
        expect(posts).toBe(1);
    });

    it('handles a failed request to become admin', async () => {
        let posted = false;
        mockAdmin({ allowed: true, elevation: ElevationStatus.None });
        server.use(
            http.post('*/api/v2/authz/admin', () => {
                posted = true;
                return HttpResponse.json({ detail: 'Forbidden' }, { status: 403 });
            }),
        );

        renderWithProviders(<AdminMenuItem />);
        await userEvent.click(await screen.findByText(BECOME));

        await waitFor(() => expect(posted).toBe(true));
    });
});
