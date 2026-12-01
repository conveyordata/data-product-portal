import type { TFunction } from 'i18next';
import type { AdminElevationResponse } from '@/store/api/services/generated/authorizationApi.ts';
import type { Role } from '@/store/api/services/generated/authorizationRolesApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';

export function isElevated(admin: AdminElevationResponse | undefined): boolean {
    return !!admin && admin.elevation !== ElevationStatus.None;
}

export function isPrivilegedRole(role: Pick<Role, 'permissions'> | undefined): boolean {
    return !!role?.permissions.includes(AuthorizationAction.GLOBAL__BECOME_ADMIN);
}

export function privilegedLockReason(t: TFunction, isAdmin: boolean, privileged: boolean): string | undefined {
    return !isAdmin && privileged ? t('Only an admin can change who may become admin') : undefined;
}
