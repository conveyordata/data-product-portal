import { parseISO } from 'date-fns';
import type { AdminElevationResponse } from '@/store/api/services/generated/authorizationApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';

export function isElevated(admin: AdminElevationResponse | undefined): boolean {
    return !!admin && admin.elevation !== ElevationStatus.None;
}

export function temporaryExpiry(admin: AdminElevationResponse | undefined): Date | undefined {
    return admin?.elevation === ElevationStatus.Temporary && admin.expiry ? parseISO(admin.expiry) : undefined;
}
