import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { selectAuthState } from '@/store/api/services/auth-slice.ts';
import { api } from '@/store/api/services/generated/usersApi.ts';
import { USER_DEACTIVATED_ERROR_DETAIL } from '@/store/common/api-errors.ts';
import { server } from '@/tests/mocks/server.ts';
import { createTestStore } from '@/tests/test-utils.tsx';

async function requestUsersFailingWith(detail: string) {
    server.use(http.get('*/api/v2/users', () => HttpResponse.json({ detail }, { status: 403 })));
    const store = createTestStore();
    await store.dispatch(api.endpoints.getUsers.initiate(undefined));
    return selectAuthState(store.getState());
}

describe('auth slice', () => {
    it('marks the session as deactivated when any request says the user is deactivated', async () => {
        expect((await requestUsersFailingWith(USER_DEACTIVATED_ERROR_DETAIL)).isDeactivated).toBe(true);
    });

    it('ignores other permission errors', async () => {
        expect((await requestUsersFailingWith('Not allowed')).isDeactivated).toBe(false);
    });
});
