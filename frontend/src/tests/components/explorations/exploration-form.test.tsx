import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { ExplorationForm } from '@/components/explorations/exploration-form/exploration-form.component.tsx';
import { mockGetDomains } from '@/tests/mocks/configurationDomains.ts';
import { mockExplorations } from '@/tests/mocks/explorations.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, waitFor } from '@/tests/test-utils.tsx';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';

const [owner, otherUser] = mockUsers;

describe('ExplorationForm', () => {
    it.each([
        { name: 'its owner', currentUser: owner, elevation: ElevationStatus.None, enabled: true },
        {
            name: 'an admin who is not the owner',
            currentUser: otherUser,
            elevation: ElevationStatus.Temporary,
            enabled: true,
        },
        { name: 'another user', currentUser: otherUser, elevation: ElevationStatus.None, enabled: false },
    ])('sets the delete button for $name to enabled=$enabled', async ({ currentUser, elevation, enabled }) => {
        mockGetDomains();
        let elevationRequested = false;
        server.use(
            http.get('*/api/v2/explorations/:id', () => HttpResponse.json({ ...mockExplorations[0], owner })),
            http.get('*/api/v2/authz/admin', () => {
                elevationRequested = true;
                return HttpResponse.json({ elevation });
            }),
        );

        renderWithProviders(<ExplorationForm explorationId="exp-1" />, {
            routerProps: { initialEntries: ['/explorations/exp-1/edit'] },
            currentUser,
        });

        const deleteButton = await screen.findByRole('button', { name: 'Delete' });
        await waitFor(() => {
            expect(elevationRequested).toBe(true);
            expect((deleteButton as HTMLButtonElement).disabled).toBe(!enabled);
        });
    });
});
