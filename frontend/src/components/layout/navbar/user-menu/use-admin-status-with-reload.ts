import { useEffect, useRef } from 'react';

import { useIsAdminQuery } from '@/store/api/services/generated/authorizationApi.ts';

const PAST_EXPIRY_RECHECK_MS = 60_000;

export function useAdminStatusWithReload() {
    const { data: isAdmin, fulfilledTimeStamp, refetch: recheckAdmin } = useIsAdminQuery();
    const wasAdmin = useRef(false);

    useEffect(() => {
        if (wasAdmin.current && isAdmin?.is_admin === false) {
            window.location.reload();
            return;
        }
        wasAdmin.current = Boolean(isAdmin?.is_admin);
        if (!isAdmin?.is_admin || !isAdmin.time) {
            return;
        }

        const fetchedAt = fulfilledTimeStamp ?? Date.now();
        const msUntilAdminExpiry = new Date(`${isAdmin.time}Z`).getTime() - fetchedAt;
        const recheckAtExpiry = setTimeout(
            recheckAdmin,
            msUntilAdminExpiry > 0 ? msUntilAdminExpiry : PAST_EXPIRY_RECHECK_MS,
        );

        return () => clearTimeout(recheckAtExpiry);
    }, [isAdmin, fulfilledTimeStamp, recheckAdmin]);

    return isAdmin;
}
