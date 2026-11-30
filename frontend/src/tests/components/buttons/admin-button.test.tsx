import { HttpResponse, http } from 'msw';
import type { ReactNode } from 'react';
import { describe, expect, it } from 'vitest';
import { AdminButton } from '@/components/buttons/admin-button.tsx';
import { useCheckAccessQuery, useIsAdminQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';

const BECOME = 'Gain temporary admin privileges';
const REVOKE = 'Remove admin privileges';
const HIDDEN = 'hidden';

function AdminMenuItem() {
    const item = AdminButton({});
    const access = useCheckAccessQuery({ action: AuthorizationAction.GLOBAL__BECOME_ADMIN });
    const admin = useIsAdminQuery();
    if (!access.isSuccess || !admin.isSuccess) return null;
    return <span>{item && 'label' in item ? (item.label as ReactNode) : HIDDEN}</span>;
}

function mockAdmin({ allowed, isAdmin, time }: { allowed: boolean; isAdmin: boolean; time: string | null }) {
    server.use(
        http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed })),
        http.get('*/api/v2/authz/admin', () => HttpResponse.json({ is_admin: isAdmin, time })),
    );
}

describe('AdminButton', () => {
    it.each([
        { allowed: true, expected: BECOME },
        { allowed: false, expected: HIDDEN },
    ])('offers to become admin only when the user may ($allowed)', async ({ allowed, expected }) => {
        mockAdmin({ allowed, isAdmin: false, time: null });

        renderWithProviders(<AdminMenuItem />);

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });

    it.each([
        { time: '2099-01-01T00:00:00', expected: REVOKE },
        { time: null, expected: HIDDEN },
    ])('lets a temporary admin revoke, but not a permanent one ($time)', async ({ time, expected }) => {
        mockAdmin({ allowed: false, isAdmin: true, time });

        renderWithProviders(<AdminMenuItem />);

        expect(await screen.findByText(expected)).toBeInTheDocument();
    });
});
