import { describe, expect, it } from 'vitest';
import { IdentityAvatarWithDetails } from '@/components/identity-avatar/identity-avatar.component.tsx';
import { UserAvatarWithEmail } from '@/components/user-avatar/user-avatar-with-email.component.tsx';
import { mockGroup } from '@/tests/mocks/identities.ts';
import { mockUsers } from '@/tests/mocks/users';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

const active = mockUsers[0];
const deactivated = { ...mockUsers[1], deactivated_at: '2026-12-01T10:00:00Z' };

describe('deactivated user marker', () => {
    it('tags a deactivated user next to their name', () => {
        renderWithProviders(<UserAvatarWithEmail user={deactivated} />);

        expect(screen.getByText('Bob Jones')).toBeInTheDocument();
        expect(screen.getByText('Deactivated')).toBeInTheDocument();
    });

    it('does not tag an active user', () => {
        renderWithProviders(<UserAvatarWithEmail user={active} />);

        expect(screen.getByText('Alice Smith')).toBeInTheDocument();
        expect(screen.queryByText('Deactivated')).not.toBeInTheDocument();
    });

    it('tags a deactivated user identity but not a group', () => {
        renderWithProviders(
            <>
                <IdentityAvatarWithDetails identity={{ ...deactivated, type: 'user' }} />
                <IdentityAvatarWithDetails identity={mockGroup} />
            </>,
        );

        expect(screen.getAllByText('Deactivated')).toHaveLength(1);
    });
});
