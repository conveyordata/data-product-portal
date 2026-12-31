import { ProductOutlined, RocketOutlined } from '@ant-design/icons';
import { Flex, Space, Tabs, Typography } from 'antd';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate, useParams } from 'react-router';
import explorationOutlineIcon from '@/assets/icons/outline-icons/exploration-outline-icon.svg?react';
import { DetailPageLayout } from '@/components/detail-page-layout/detail-page-layout.component.tsx';
import { OutputPortOutlined } from '@/components/icons';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { useBreadcrumbs } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import { DeactivatedTag } from '@/components/user-avatar/deactivated-tag.component.tsx';
import { useTabParam } from '@/hooks/use-tab-param.tsx';
import { ExplorationInputPorts } from '@/pages/exploration/components/exploration-input-ports.tsx';
import { ExplorationStart } from '@/pages/exploration/components/exploration-start.tsx';
import { ExplorationTabKeys } from '@/pages/exploration/exploration-tab-keys.ts';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { useGetExplorationQuery } from '@/store/api/services/generated/explorationsApi.ts';
import { ApplicationPaths, DynamicPathParams } from '@/types/navigation.ts';
import { isElevated } from '@/utils/admin.helper.ts';
import { getDynamicRoutePath } from '@/utils/routes.helper.ts';

export function ExplorationPage() {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);
    const { data: admin } = useGetAdminElevationQuery();
    const { explorationId = undefined } = useParams();
    const { activeTab, onTabChange } = useTabParam(ExplorationTabKeys.Start, Object.values(ExplorationTabKeys));

    const { data: exploration, error: fetchingExplorationError } = useGetExplorationQuery(explorationId ?? '', {
        skip: explorationId === undefined,
    });
    const { setBreadcrumbs } = useBreadcrumbs();
    useEffect(() => {
        setBreadcrumbs([
            {
                title: (
                    <>
                        <ProductOutlined />
                        {t('Product Studio')}
                    </>
                ),
                path: ApplicationPaths.Studio,
            },
            { title: exploration?.name },
        ]);
    }, [setBreadcrumbs, exploration, t]);
    if (explorationId === undefined || explorationId === null) {
        navigate(ApplicationPaths.Studio, { replace: true });
        return null;
    }
    if (fetchingExplorationError) {
        navigate(ApplicationPaths.Studio, { replace: true });
        return null;
    }

    // Deleting is the only action on the edit page, and admins can delete every Exploration
    const canEdit = isElevated(admin) || (!!currentUser && exploration?.owner.id === currentUser.id);

    return (
        <DetailPageLayout
            icon={<CustomSvgIconLoader iconComponent={explorationOutlineIcon} size="large" />}
            title={exploration?.name ?? ''}
            editPath={
                canEdit
                    ? getDynamicRoutePath(
                          ApplicationPaths.ExplorationEdit,
                          DynamicPathParams.ExplorationId,
                          explorationId,
                      )
                    : undefined
            }
        >
            <Space size="large">
                <Flex gap="small">
                    <Typography.Text strong>{t('Domain')}</Typography.Text>
                    <Typography.Text>{exploration?.domain.name}</Typography.Text>
                </Flex>
                <Flex gap="small">
                    <Typography.Text strong>{t('Owner')}</Typography.Text>
                    <Typography.Text>{`${exploration?.owner?.first_name} ${exploration?.owner?.last_name} <${exploration?.owner?.email}>`}</Typography.Text>
                    <DeactivatedTag user={exploration?.owner} />
                </Flex>
                <Flex gap="small">
                    <Typography.Text strong>{t('Namespace')}</Typography.Text>
                    <Typography.Text>{exploration?.namespace}</Typography.Text>
                </Flex>
            </Space>
            <Typography.Paragraph italic>{exploration?.description}</Typography.Paragraph>
            <Tabs
                activeKey={activeTab}
                onChange={onTabChange}
                items={[
                    {
                        label: t('Start Exploring'),
                        icon: <RocketOutlined />,
                        key: ExplorationTabKeys.Start,
                        children: <ExplorationStart />,
                    },
                    {
                        label: <Typography.Text>{t('Input Ports')}</Typography.Text>,
                        key: ExplorationTabKeys.InputPorts,
                        icon: <OutputPortOutlined />,
                        children: <ExplorationInputPorts explorationId={explorationId} />,
                    },
                ]}
            />
        </DetailPageLayout>
    );
}
