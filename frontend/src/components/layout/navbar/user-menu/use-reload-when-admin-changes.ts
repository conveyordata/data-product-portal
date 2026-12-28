import { useEffect, useRef } from 'react';

import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { isElevated, temporaryExpiry } from '@/utils/admin.helper.ts';

const PAST_EXPIRY_RECHECK_MS = 60_000;

export function useReloadWhenAdminChanges() {
    const { data: admin, refetch: recheckAdmin } = useGetAdminElevationQuery();
    const wasAdmin = useRef<boolean | undefined>(undefined);

    useEffect(() => {
        if (!admin) {
            return;
        }
        const isAdmin = isElevated(admin);
        if (wasAdmin.current !== undefined && wasAdmin.current !== isAdmin) {
            window.location.reload();
            return;
        }
        wasAdmin.current = isAdmin;
        const expiry = temporaryExpiry(admin);
        if (!expiry) {
            return;
        }

        const msUntilAdminExpiry = expiry.getTime() - Date.now();
        let recheckUntilAdminChanges: ReturnType<typeof setInterval> | undefined;
        const recheckAtExpiry = setTimeout(
            () => {
                recheckAdmin();
                recheckUntilAdminChanges = setInterval(recheckAdmin, PAST_EXPIRY_RECHECK_MS);
            },
            msUntilAdminExpiry > 0 ? msUntilAdminExpiry : PAST_EXPIRY_RECHECK_MS,
        );

        return () => {
            clearTimeout(recheckAtExpiry);
            clearInterval(recheckUntilAdminChanges);
        };
    }, [admin, recheckAdmin]);
}
