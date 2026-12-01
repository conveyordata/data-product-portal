import { useEffect, useRef } from 'react';

import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { isElevated, temporaryExpiry } from '@/utils/admin.helper.ts';

const PAST_EXPIRY_RECHECK_MS = 60_000;

export function useReloadWhenAdminChanges() {
    const { data: admin, fulfilledTimeStamp, refetch: recheckAdmin } = useGetAdminElevationQuery();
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

        const fetchedAt = fulfilledTimeStamp ?? Date.now();
        const msUntilAdminExpiry = expiry.getTime() - fetchedAt;
        const recheckAtExpiry = setTimeout(
            recheckAdmin,
            msUntilAdminExpiry > 0 ? msUntilAdminExpiry : PAST_EXPIRY_RECHECK_MS,
        );

        return () => clearTimeout(recheckAtExpiry);
    }, [admin, fulfilledTimeStamp, recheckAdmin]);
}
