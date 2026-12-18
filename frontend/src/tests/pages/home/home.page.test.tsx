import { describe, expect, it } from 'vitest';
import { Home } from '@/pages/home/home.page.tsx';
import { mockUserNotifications, notifiedUser } from '@/tests/mocks/userNotifications.ts';
import { mockUserPendingActions } from '@/tests/mocks/userPendingActions.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

describe('Home', () => {
    it('renders Ant Design components with the home font family', async () => {
        mockUserPendingActions([]);
        mockUserNotifications([]);

        renderWithProviders(<Home />, { routerProps: { initialEntries: ['/'] }, currentUser: notifiedUser });

        await screen.findAllByRole('button');
        const css = Array.from(document.querySelectorAll('style'))
            .map((style) => style.textContent)
            .join('');
        expect(css).toContain('--ant-font-family:var(--home-font-family)');
    });
});
