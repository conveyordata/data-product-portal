import { Tag } from 'antd';
import { useTranslation } from 'react-i18next';

export function DeactivatedTag({ user }: { user?: { deactivated_at?: string | null } | null }) {
    const { t } = useTranslation();

    if (!user?.deactivated_at) {
        return null;
    }
    return <Tag>{t('Deactivated')}</Tag>;
}
