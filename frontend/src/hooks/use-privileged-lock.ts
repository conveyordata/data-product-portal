import { useTranslation } from 'react-i18next';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { isElevated } from '@/utils/admin.helper.ts';

export function usePrivilegedLock(): string | undefined {
    const { t } = useTranslation();
    const { data: admin } = useGetAdminElevationQuery();
    return isElevated(admin) ? undefined : t('Only an admin can change who may become admin');
}
