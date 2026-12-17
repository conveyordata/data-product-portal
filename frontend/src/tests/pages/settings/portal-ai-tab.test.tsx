import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { PortalAiTab } from '@/pages/settings/components/settings-tabs/portal-ai-tab/portal-ai-tab.component.tsx';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ENDPOINT = '*/api/v2/assistant/settings';

describe('PortalAiTab', () => {
    it('saves the organisation context', async () => {
        let saved: unknown;
        server.use(
            http.get(ENDPOINT, () => HttpResponse.json({ organisation_context: 'We are Acme.' })),
            http.put(ENDPOINT, async ({ request }) => {
                saved = await request.json();
                return HttpResponse.json(null);
            }),
        );
        const user = userEvent.setup();
        renderWithProviders(<PortalAiTab />);

        const field = await screen.findByLabelText('Context for the Portal AI');
        expect(field).toHaveValue('We are Acme.');
        await user.type(field, ' Ask #data-help.');
        await user.click(screen.getByText('Save'));

        await waitFor(() => expect(saved).toEqual({ organisation_context: 'We are Acme. Ask #data-help.' }));
    });
});
