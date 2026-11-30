import { HttpResponse, http } from 'msw';
import type { ReactNode } from 'react';
import { describe, expect, it } from 'vitest';
import { AdminButton } from '@/components/buttons/admin-button.tsx';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

function AdminMenuItem() {
    const item = AdminButton({});
    return item && 'label' in item ? <span>{item.label as ReactNode}</span> : null;
}

describe('AdminButton', () => {
    it.each([
        { allowed: true, shown: true },
        { allowed: false, shown: false },
    ])('offers to become admin only when the user may ($allowed)', async ({ allowed, shown }) => {
        server.use(http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed })));

        renderWithProviders(<AdminMenuItem />);

        if (shown) {
            expect(await screen.findByText('Gain temporary admin privileges')).toBeInTheDocument();
        } else {
            await new Promise((resolve) => setTimeout(resolve, 50));
            expect(screen.queryByText('Gain temporary admin privileges')).not.toBeInTheDocument();
        }
    });

    it.each([
        { time: '2099-01-01T00:00:00', label: 'Remove admin privileges', shown: true },
        { time: null, label: 'Remove admin privileges', shown: false },
    ])('lets a temporary admin revoke, but not a permanent one ($time)', async ({ time, label, shown }) => {
        server.use(
            http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed: false })),
            http.get('*/api/v2/authz/admin', () => HttpResponse.json({ is_admin: true, time })),
        );

        renderWithProviders(<AdminMenuItem />);

        if (shown) {
            expect(await screen.findByText(label)).toBeInTheDocument();
        } else {
            await new Promise((resolve) => setTimeout(resolve, 50));
            expect(screen.queryByText(label)).not.toBeInTheDocument();
        }
    });
});
