import { useTranslation } from 'react-i18next';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { isElevated } from '@/utils/admin.helper.ts';

export type PrivilegedLock = (privileged: boolean) => string | undefined;

export function usePrivilegedLock(): PrivilegedLock {
    const { t } = useTranslation();
    const { data: admin } = useGetAdminElevationQuery();
    const isAdmin = isElevated(admin);
    return (privileged) => (!isAdmin && privileged ? t('Only an admin can change who may become admin') : undefined);
}
