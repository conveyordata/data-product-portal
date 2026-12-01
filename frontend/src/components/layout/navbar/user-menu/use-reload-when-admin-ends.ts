import { useEffect, useRef } from 'react';

import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { isElevated } from '@/utils/admin.helper.ts';

const PAST_EXPIRY_RECHECK_MS = 60_000;

export function useReloadWhenAdminEnds() {
    const { data: admin, fulfilledTimeStamp, refetch: recheckAdmin } = useGetAdminElevationQuery();
    const wasAdmin = useRef(false);

    useEffect(() => {
        if (wasAdmin.current && admin?.elevation === ElevationStatus.None) {
            window.location.reload();
            return;
        }
        wasAdmin.current = isElevated(admin);
        if (admin?.elevation !== ElevationStatus.Temporary || !admin.expiry) {
            return;
        }

        const fetchedAt = fulfilledTimeStamp ?? Date.now();
        const msUntilAdminExpiry = new Date(`${admin.expiry}Z`).getTime() - fetchedAt;
        const recheckAtExpiry = setTimeout(
            recheckAdmin,
            msUntilAdminExpiry > 0 ? msUntilAdminExpiry : PAST_EXPIRY_RECHECK_MS,
        );

        return () => clearTimeout(recheckAtExpiry);
    }, [admin, fulfilledTimeStamp, recheckAdmin]);
}
