import type { AdminElevationResponse } from '@/store/api/services/generated/authorizationApi.ts';
import type { Role } from '@/store/api/services/generated/authorizationRolesApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { parseUTCString } from '@/utils/date.helper.ts';

export function isElevated(admin: AdminElevationResponse | undefined): boolean {
    return !!admin && admin.elevation !== ElevationStatus.None;
}

export function temporaryExpiry(admin: AdminElevationResponse | undefined): Date | undefined {
    return admin?.elevation === ElevationStatus.Temporary && admin.expiry ? parseUTCString(admin.expiry) : undefined;
}

export function isPrivilegedRole(role: Pick<Role, 'permissions'> | undefined): boolean {
    return !!role?.permissions.includes(AuthorizationAction.GLOBAL__BECOME_ADMIN);
}
