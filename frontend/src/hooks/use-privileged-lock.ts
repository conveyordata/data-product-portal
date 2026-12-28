import { useTranslation } from 'react-i18next';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { isElevated } from '@/utils/admin.helper.ts';

export function usePrivilegedLock(): (privileged: boolean) => string | undefined {
    const { t } = useTranslation();
    const { data: admin } = useGetAdminElevationQuery();
    return (privileged) =>
        privileged && !isElevated(admin) ? t('Only an admin can change who may become admin') : undefined;
}
