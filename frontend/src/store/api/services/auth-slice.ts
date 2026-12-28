import type { PayloadAction } from '@reduxjs/toolkit';
import { createSlice, isRejectedWithValue } from '@reduxjs/toolkit';
import { api } from '@/store/api/services/generated/completeServiceApi.ts';
import type { User } from '@/store/api/services/generated/usersApi.ts';
import { isUserDeactivatedError } from '@/store/common/api-errors.ts';

type AuthState = {
    user?: User;
    isLoading: boolean;
    isDeactivated: boolean;
};

const authSlice = createSlice({
    name: 'auth',
    initialState: { user: undefined, isLoading: true, isDeactivated: false } as AuthState,
    reducers: {
        setCredentials: (
            state,
            {
                payload: { user },
            }: PayloadAction<{
                user?: User;
            }>,
        ) => {
            state.user = user;
            state.isLoading = false;
        },
    },
    extraReducers: (builder) => {
        builder.addMatcher(api.endpoints.getCurrentUser.matchFulfilled, (state, { payload }) => {
            state.user = payload;
            state.isLoading = false;
            state.isDeactivated = false;
        });
        builder.addMatcher(isRejectedWithValue, (state, { payload }) => {
            if (isUserDeactivatedError(payload)) {
                state.isDeactivated = true;
            }
        });
    },
    selectors: {
        selectAuthState: (state) => state,
        selectCurrentUser: (state) => state.user,
    },
});

export const { setCredentials } = authSlice.actions;

export default authSlice.reducer;

export const { selectAuthState, selectCurrentUser } = authSlice.selectors;
