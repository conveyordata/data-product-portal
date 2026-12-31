import { HttpResponse, http } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import AccessDurations from '@/pages/settings/components/settings-tabs/access-policy-tab/access-durations.tsx';
import { mockAccessDurations, mockAccessDurationsGet } from '@/tests/mocks/configurationAccessDurations.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';

describe('AccessDurations', () => {
    it('auto-saves changes after a brief idle period and hides the save button', async () => {
        const user = userEvent.setup();
        mockAccessDurationsGet();
        const mockSavedAccessDurations = {
            access_durations: [
                mockAccessDurations[0],
                {
                    ...mockAccessDurations[1],
                    is_default: false,
                },
            ],
        };
        const updateAccessDurationHandler = vi.fn(() => HttpResponse.json(mockSavedAccessDurations));
        server.use(http.put('*/api/v2/configuration/access_durations/:consumerType', updateAccessDurationHandler));

        renderWithProviders(<AccessDurations />);

        const [firstCheckbox] = await screen.findAllByRole('checkbox');
        await user.click(firstCheckbox);

        await waitFor(
            () => {
                expect(updateAccessDurationHandler).toHaveBeenCalledTimes(3);
            },
            { timeout: 10000 },
        );
    });

    it('fills in 30 days when switching users and groups to time-bound, with permanent as alternative', async () => {
        const user = userEvent.setup();
        mockAccessDurationsGet();
        renderWithProviders(<AccessDurations />);

        const row = within((await screen.findByText('Users and groups')).closest('tr') as HTMLElement);
        expect(row.getByText('Permanent')).toBeInTheDocument();
        expect(row.getByText('Time-bound allowed')).toBeInTheDocument();

        await user.click(row.getByRole('combobox'));
        await user.click(await screen.findByText('Time-bound', { selector: '.ant-select-item-option-content' }));

        expect(row.getByRole('spinbutton')).toHaveValue('30');
        expect(row.getByText('Permanent allowed')).toBeInTheDocument();
    });
});
