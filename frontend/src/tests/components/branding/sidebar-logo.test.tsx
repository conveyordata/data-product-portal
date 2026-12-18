import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { SidebarLogo } from '@/components/branding/sidebar-logo/sidebar-logo.tsx';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, waitFor } from '@/tests/test-utils.tsx';

describe('SidebarLogo', () => {
    it('shows the configured portal name in the sidebar and the browser tab', async () => {
        server.use(
            http.get('*/api/v2/configuration/theme_settings', () => HttpResponse.json({ portal_name: 'Acme Portal' })),
        );

        renderWithProviders(<SidebarLogo />);

        expect(await screen.findByText('Acme Portal')).toBeInTheDocument();
        await waitFor(() => expect(document.title).toBe('Acme Portal'));
    });

    it('falls back to the default title when no settings are loaded', async () => {
        server.use(http.get('*/api/v2/configuration/theme_settings', () => new HttpResponse(null, { status: 500 })));

        renderWithProviders(<SidebarLogo />);

        expect(await screen.findByText('Friet Portal')).toBeInTheDocument();
        await waitFor(() => expect(document.title).toBe('Friet Portal'));
    });
});
