import { ProductOutlined, ShopOutlined } from '@ant-design/icons';
import { Flex } from 'antd';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocation, useParams } from 'react-router';

import outputPortOutlineIcon from '@/assets/icons/outline-icons/output-port-outline-icon.svg?react';
import { IdentityAccessOverview } from '@/components/data-access/identity-access-overview/identity-access-overview.component';
import { DetailPageLayout } from '@/components/detail-page-layout/detail-page-layout.component.tsx';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component';
import { useBreadcrumbs } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner';
import { OutputPortAccessIcon } from '@/components/output-ports/output-port-access-icon/output-port-access-icon.tsx';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import { DatasetActions } from '@/pages/output-port/components/dataset-actions/dataset-actions.component';
import { OutputPortDescription } from '@/pages/output-port/components/dataset-description/output-port-description.tsx';
import { DatasetQuality } from '@/pages/output-port/components/dataset-quality/dataset-quality.component.tsx';
import { DatasetTabs } from '@/pages/output-port/components/dataset-tabs/dataset-tabs';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { useGetDataProductQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { useGetOutputPortQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { ApplicationPaths, createDataProductIdPath, DynamicPathParams } from '@/types/navigation';
import { useGetDatasetOwners } from '@/utils/dataset-user-role.helper';

export function OutputPort() {
    const { t } = useTranslation();
    const { datasetId = '', dataProductId = '' } = useParams();

    const { data: outputPort, isLoading } = useGetOutputPortQuery(
        { dataProductId, id: datasetId },
        { skip: !dataProductId || !datasetId },
    );
    const { data: data_product_access, isLoading: isLoadingDataProductAccess } = useCheckAccessQuery(
        {
            resource: dataProductId,
            action: AuthorizationAction.HIDDEN__DATA_PRODUCT__READ,
        },
        { skip: !dataProductId },
    );
    const { data: data_product, isLoading: isLoadingDataProduct } = useGetDataProductQuery(dataProductId, {
        skip: !data_product_access?.allowed,
    });
    const { data: edit_access } = useCheckAccessQuery(
        {
            resource: datasetId,
            action: AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES,
        },
        { skip: !datasetId },
    );
    const canEdit = edit_access?.allowed || false;
    const { pathname } = useLocation();
    const { setBreadcrumbs } = useBreadcrumbs();
    useEffect(() => {
        if (pathname.includes('studio')) {
            setBreadcrumbs([
                {
                    title: (
                        <>
                            <ProductOutlined /> {t('Product Studio')}
                        </>
                    ),
                    path: ApplicationPaths.Studio,
                },
                ...(data_product
                    ? [{ title: <>{data_product.name}</>, path: createDataProductIdPath(dataProductId) }]
                    : []),
                { title: <>{outputPort?.name}</> },
            ]);
        } else {
            setBreadcrumbs([
                {
                    title: (
                        <>
                            <ShopOutlined /> {t('Marketplace')}
                        </>
                    ),
                    path: ApplicationPaths.Marketplace,
                },
                ...(data_product
                    ? [{ title: <>{data_product.name}</>, path: createDataProductIdPath(dataProductId) }]
                    : []),
                { title: <>{outputPort?.name}</> },
            ]);
        }
    }, [setBreadcrumbs, data_product, outputPort, dataProductId, pathname, t]);

    const datasetOwners = useGetDatasetOwners(outputPort?.id);

    if (isLoading || isLoadingDataProductAccess || isLoadingDataProduct) return <LoadingSpinner />;

    if (!outputPort) return null;

    return (
        <DetailPageLayout
            icon={<CustomSvgIconLoader iconComponent={outputPortOutlineIcon} size="large" />}
            title={outputPort.name}
            titleExtra={
                <Flex>
                    <OutputPortAccessIcon accessType={outputPort.access_type} />
                    <AllowedConsumersLabel allowedConsumers={outputPort.allowed_consumers} />
                </Flex>
            }
            edit={
                canEdit
                    ? {
                          path: ApplicationPaths.MarketPlaceOutputPortEdit.replace(
                              `:${DynamicPathParams.DatasetId}`,
                              datasetId,
                          ).replace(`:${DynamicPathParams.DataProductId}`, dataProductId),
                          tooltip: t('Edit Output Port'),
                      }
                    : undefined
            }
            sidebar={
                <>
                    <DatasetActions datasetId={datasetId} />
                    <DatasetQuality dataProductId={outputPort?.data_product_id} datasetId={datasetId} />
                    <IdentityAccessOverview
                        identities={datasetOwners?.map((owner) => ({ ...owner, type: 'user' }))}
                        title={t('Output Port Owners')}
                    />
                </>
            }
        >
            <OutputPortDescription
                lifecycle={outputPort.lifecycle}
                data_product={data_product}
                description={outputPort.description}
                domain={outputPort.domain.name}
                namespace={outputPort.namespace}
                tags={[...outputPort.tags, ...outputPort.rolled_up_tags.map((tag) => ({ rolled_up: true, ...tag }))]}
            />
            <DatasetTabs datasetId={outputPort.id} dataProductId={dataProductId} isLoading={isLoading} />
        </DetailPageLayout>
    );
}
