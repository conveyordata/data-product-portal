import { Menu, type MenuProps } from 'antd';
import { delay, HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { useAdminMenuItem } from '@/components/layout/navbar/user-menu/use-admin-menu-item.tsx';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';

const BECOME = 'Gain temporary admin privileges';
const REVOKE = 'Remove admin privileges';
const HIDDEN = 'hidden';

type MenuItem = Required<MenuProps>['items'][number];

function AdminMenuItem() {
    const item = useAdminMenuItem();
    const admin = useGetAdminElevationQuery();
    if (!admin.isSuccess) return null;
    return <Label item={item} />;
}

function AdminMenuItemRightAway() {
    return <Label item={useAdminMenuItem()} />;
}

function Label({ item }: { item: MenuItem }) {
    return item ? <Menu items={[item]} /> : <span>{HIDDEN}</span>;
}

function mockAdmin(elevation: ElevationStatus) {
    server.use(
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
        { canBecomeAdmin: true, expected: BECOME },
        { canBecomeAdmin: false, expected: HIDDEN },
    ])('offers to become admin only when the user may ($canBecomeAdmin)', async ({ canBecomeAdmin, expected }) => {
        mockAdmin(ElevationStatus.None);

        renderWithProviders(<AdminMenuItem />, {
            currentUser: { ...mockUsers[0], can_become_admin: canBecomeAdmin },
        });

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });

    it.each([
        { elevation: ElevationStatus.Temporary, expected: REVOKE },
        { elevation: ElevationStatus.Permanent, expected: HIDDEN },
    ])('lets a temporary admin revoke, but not a permanent one ($elevation)', async ({ elevation, expected }) => {
        mockAdmin(elevation);

        renderWithProviders(<AdminMenuItem />, { currentUser: { ...mockUsers[0], can_become_admin: false } });

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });

    it('offers nothing until it knows whether the user is admin', async () => {
        server.use(
            http.get('*/api/v2/authz/admin', async () => {
                await delay('infinite');
                return HttpResponse.json({});
            }),
        );

        renderWithProviders(<AdminMenuItemRightAway />, { currentUser: { ...mockUsers[0], can_become_admin: true } });

        expect(await screen.findByText(HIDDEN)).toBeInTheDocument();
    });

    it('disables the item while the request to become admin runs', async () => {
        let posts = 0;
        mockAdmin(ElevationStatus.None);
        server.use(
            http.post('*/api/v2/authz/admin', async () => {
                posts++;
                await delay('infinite');
                return HttpResponse.json({});
            }),
        );

        renderWithProviders(<AdminMenuItem />, { currentUser: { ...mockUsers[0], can_become_admin: true } });
        await userEvent.click(await screen.findByText(BECOME));
        await waitFor(() => expect(posts).toBe(1));
        await userEvent.click(screen.getByText(BECOME));

        expect(screen.getByText(BECOME).closest('li')).toHaveAttribute('aria-disabled', 'true');
        expect(posts).toBe(1);
    });

    it('handles a failed request to become admin', async () => {
        let posted = false;
        mockAdmin(ElevationStatus.None);
        server.use(
            http.post('*/api/v2/authz/admin', () => {
                posted = true;
                return HttpResponse.json({ detail: 'Forbidden' }, { status: 403 });
            }),
        );

        renderWithProviders(<AdminMenuItem />, { currentUser: { ...mockUsers[0], can_become_admin: true } });
        await userEvent.click(await screen.findByText(BECOME));

        await waitFor(() => expect(posted).toBe(true));
    });
});
