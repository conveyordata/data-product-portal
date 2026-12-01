import { ProductOutlined, ShopOutlined } from '@ant-design/icons';
import { Avatar, Button, Card, Flex, Segmented, Space, Tooltip, Typography, theme } from 'antd';
import { type ReactNode, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router';
import { DataProductVisibilityIcon } from '@/components/data-products/data-product-visibility-icon.tsx';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { useBreadcrumbs } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { UserAvatar } from '@/components/user-avatar/user-avatar.component.tsx';
import { DataProductDescription } from '@/pages/data-product/components/data-product-description/data-product-description.tsx';
import { AboutTab } from '@/pages/data-product/components/data-product-tabs/about-tab/about-tab.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    useGetDataProductQuery,
    useGetDataProductRolledUpTagsQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { ApplicationPaths, createDataProductIdPath } from '@/types/navigation.ts';
import { getDataProductTypeIcon } from '@/utils/data-product-type-icon.helper.ts';
import { useGetDataProductOwners } from '@/utils/data-product-user-role.helper.ts';
import { BuiltFromSection } from './components/built-from-section.tsx';
import { OutputPortsSection } from './components/output-ports-section.tsx';

const ABOUT_MAX_HEIGHT = 240;

enum SectionLook {
    White = 'white',
    Grey = 'grey',
    OutputPortsBox = 'output-ports-box',
}

export function MarketplaceDataProduct() {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const navigate = useNavigate();
    const { dataProductId = '' } = useParams();
    const [sectionLook, setSectionLook] = useState(SectionLook.White);

    const { data: dataProduct, isFetching: isFetchingDataProduct } = useGetDataProductQuery(dataProductId, {
        skip: !dataProductId,
    });
    const { data: { rolled_up_tags: rolledUpTags = [] } = {} } = useGetDataProductRolledUpTagsQuery(dataProductId, {
        skip: !dataProductId,
    });
    const { data: editAccess } = useCheckAccessQuery(
        { resource: dataProductId, action: AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES },
        { skip: !dataProductId },
    );
    const dataProductOwners = useGetDataProductOwners(dataProduct?.id) ?? [];
    const dataProductTypeIcon = useMemo(
        () => getDataProductTypeIcon(dataProduct?.type?.icon_key),
        [dataProduct?.type?.icon_key],
    );

    const { setBreadcrumbs } = useBreadcrumbs();
    useEffect(() => {
        setBreadcrumbs([
            {
                title: (
                    <>
                        <ShopOutlined />
                        {t('Marketplace')}
                    </>
                ),
                path: ApplicationPaths.Marketplace,
            },
            { title: dataProduct?.name },
        ]);
    }, [setBreadcrumbs, dataProduct, t]);

    if (isFetchingDataProduct && !dataProduct) return <LoadingSpinner />;

    if (!dataProduct) {
        navigate(ApplicationPaths.Marketplace, { replace: true });
        return null;
    }

    return (
        <Flex
            vertical
            gap="medium"
            data-page-background={sectionLook === SectionLook.OutputPortsBox ? undefined : 'layout'}
        >
            <Segmented<SectionLook>
                value={sectionLook}
                onChange={setSectionLook}
                options={[
                    { value: SectionLook.White, label: t('White sections') },
                    { value: SectionLook.Grey, label: t('All on grey') },
                    { value: SectionLook.OutputPortsBox, label: t('Grey box for Output Ports') },
                ]}
                style={{ alignSelf: 'flex-end' }}
            />
            <PageSection look={sectionLook}>
                <Flex vertical gap="medium">
                    <Flex justify="space-between" align="flex-start" gap="medium">
                        <Flex gap="medium" align="center">
                            <CustomSvgIconLoader iconComponent={dataProductTypeIcon} hasRoundBorder />
                            <Typography.Title level={3} ellipsis={{ tooltip: true, rows: 2 }} style={{ margin: 0 }}>
                                {dataProduct.name}
                            </Typography.Title>
                            <DataProductVisibilityIcon visibility={dataProduct.visibility} />
                        </Flex>
                        {editAccess?.allowed && (
                            <Button
                                icon={<ProductOutlined />}
                                onClick={() => navigate(createDataProductIdPath(dataProduct.id))}
                            >
                                {t('Open in Product Studio')}
                            </Button>
                        )}
                    </Flex>
                    <DataProductDescription
                        lifecycle={dataProduct.lifecycle}
                        type={dataProduct.type.name}
                        description={dataProduct.description}
                        domain={dataProduct.domain.name}
                        namespace={dataProduct.namespace}
                        environments={dataProduct.environments}
                        tags={[...dataProduct.tags, ...rolledUpTags.map((tag) => ({ rolled_up: true, ...tag }))]}
                    />
                    {dataProductOwners.length > 0 && (
                        <Space>
                            <Typography.Text strong>{t('Data Product Owners')}</Typography.Text>
                            <Avatar.Group>
                                {dataProductOwners.map((owner) => (
                                    <Tooltip key={owner.id} title={`${owner.first_name} ${owner.last_name}`}>
                                        <UserAvatar user={owner} color={token.colorPrimary} size="small" />
                                    </Tooltip>
                                ))}
                            </Avatar.Group>
                        </Space>
                    )}
                </Flex>
            </PageSection>
            <PageSection look={sectionLook}>
                <Flex vertical gap="small">
                    <Typography.Title level={4} style={{ margin: 0 }}>
                        {t('About')}
                    </Typography.Title>
                    <AboutTab dataProductId={dataProduct.id} maxContentHeight={ABOUT_MAX_HEIGHT} />
                </Flex>
            </PageSection>
            {sectionLook === SectionLook.OutputPortsBox ? (
                <div
                    style={{
                        background: token.colorBgLayout,
                        borderRadius: token.borderRadiusLG,
                        padding: token.padding,
                    }}
                >
                    <OutputPortsSection dataProductId={dataProduct.id} />
                </div>
            ) : (
                <OutputPortsSection dataProductId={dataProduct.id} />
            )}
            <PageSection look={sectionLook}>
                <BuiltFromSection dataProductId={dataProduct.id} />
            </PageSection>
        </Flex>
    );
}

function PageSection({ look, children }: { look: SectionLook; children: ReactNode }) {
    return look === SectionLook.White ? <Card variant="borderless">{children}</Card> : children;
}
