import { QuestionCircleOutlined } from '@ant-design/icons';
import { Descriptions, type DescriptionsProps, Divider, Flex, Tooltip, Typography, theme } from 'antd';

const { Title } = Typography;

import type { TFunction } from 'i18next';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import AccessModeTag from '@/components/access-modes/access-mode.component.tsx';
import { DataProductSettings } from '@/components/data-products/data-product-settings/data-product-settings.component';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner';
import {
    AccessDurationSection,
    AccessTypeSection,
} from '@/components/output-ports/output-port-form/output-port-form.component.tsx';
import { DESCRIPTIONS_LABEL_WIDTH } from '@/constants/form.constants.ts';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    AccessDurationConsumerType,
    useGetAllAccessDurationsQuery,
} from '@/store/api/services/generated/configurationAccessDurationsApi.ts';
import { DataProductVisibility, useGetDataProductQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import {
    AccessDurationType,
    type OutputPortAccessDuration,
    type OutputPortUpdate,
    useGetOutputPortAccessDurationsQuery,
    useGetOutputPortQuery,
    useUpdateOutputPortMutation,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { dispatchMessage } from '@/utils/feedback.ts';

type Props = {
    outputPortId: string;
    dataProductId: string;
};

function formatAccessDuration(duration: OutputPortAccessDuration, t: TFunction): string {
    return duration.access_duration_type === AccessDurationType.Permanent
        ? t('Permanent')
        : t('{{count}} days', { count: duration.days });
}

export function SettingsTab({ outputPortId, dataProductId }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const { data: outputPort, isLoading } = useGetOutputPortQuery(
        { id: outputPortId, dataProductId },
        { skip: !outputPortId || !dataProductId },
    );
    const { data: accessDurations } = useGetOutputPortAccessDurationsQuery(
        { dataProductId, id: outputPortId },
        { skip: !outputPortId || !dataProductId },
    );
    const { data: dataProduct } = useGetDataProductQuery(dataProductId || '');
    const { data: edit_access } = useCheckAccessQuery(
        { resource: outputPortId, action: AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES },
        { skip: !outputPortId },
    );
    const canEditAccess = edit_access?.allowed || false;
    const { data: { access_durations: allDurations = [] } = {} } = useGetAllAccessDurationsQuery();
    const [updateOutputPort] = useUpdateOutputPortMutation();

    const [accessTypeId, setAccessTypeId] = useState(outputPort?.access_type.id);
    const [dataProductDuration, setDataProductDuration] = useState(outputPort?.data_product_access_duration_type);
    const [explorationDuration, setExplorationDuration] = useState(outputPort?.exploration_access_duration_type);
    const [identityDuration, setIdentityDuration] = useState(outputPort?.identity_access_duration_type);

    useEffect(() => setAccessTypeId(outputPort?.access_type.id), [outputPort?.access_type.id]);
    useEffect(
        () => setDataProductDuration(outputPort?.data_product_access_duration_type),
        [outputPort?.data_product_access_duration_type],
    );
    useEffect(
        () => setExplorationDuration(outputPort?.exploration_access_duration_type),
        [outputPort?.exploration_access_duration_type],
    );
    useEffect(
        () => setIdentityDuration(outputPort?.identity_access_duration_type),
        [outputPort?.identity_access_duration_type],
    );

    if (isLoading) {
        return <LoadingSpinner />;
    }

    if (!outputPort) {
        return null;
    }

    async function saveAccessField(
        partial: Partial<
            Pick<
                OutputPortUpdate,
                | 'access_type_id'
                | 'data_product_access_duration_type'
                | 'exploration_access_duration_type'
                | 'identity_access_duration_type'
            >
        >,
        revert: () => void,
    ) {
        if (!outputPort) return;
        try {
            await updateOutputPort({
                id: outputPortId,
                dataProductId,
                outputPortUpdate: {
                    name: outputPort.name,
                    namespace: outputPort.namespace,
                    description: outputPort.description,
                    tag_ids: outputPort.tags.map((tag) => tag.id),
                    lifecycle_id: outputPort.lifecycle?.id ?? null,
                    access_type_id: outputPort.access_type.id,
                    data_product_access_duration_type: outputPort.data_product_access_duration_type,
                    exploration_access_duration_type: outputPort.exploration_access_duration_type,
                    identity_access_duration_type: outputPort.identity_access_duration_type,
                    ...partial,
                },
            }).unwrap();
            dispatchMessage({ content: t('Output Port updated successfully'), type: 'success' });
        } catch {
            revert();
            dispatchMessage({ content: t('Could not update Output Port'), type: 'error' });
        }
    }

    const durationsFor = (consumerType: AccessDurationConsumerType) =>
        allDurations.filter((d) => d.consumer_type === consumerType);

    const labelWithTooltip = (label: string, tooltip: string) => (
        <Flex align="center" gap="small">
            <span>{label}</span>
            <Tooltip title={tooltip}>
                <QuestionCircleOutlined style={{ color: token.colorTextTertiary }} />
            </Tooltip>
        </Flex>
    );

    const durationTooltip = t(
        'Access duration policy configured by the administrator. This applies when someone requests access to this Output Port.',
    );

    const items: DescriptionsProps['items'] = [
        {
            key: 'access_type',
            label: labelWithTooltip(
                t('Access Type'),
                t('The access type of the Output Port, which determines who can see and access it'),
            ),
            span: 2,
            children: canEditAccess ? (
                <AccessTypeSection
                    value={accessTypeId}
                    onChange={(value) => {
                        const previous = accessTypeId;
                        setAccessTypeId(value);
                        saveAccessField({ access_type_id: value }, () => setAccessTypeId(previous));
                    }}
                    hiddenDataProduct={dataProduct?.visibility === DataProductVisibility.Hidden}
                />
            ) : (
                outputPort.access_type.name
            ),
        },
        ...(accessDurations
            ? [
                  {
                      key: 'access-duration-data-products',
                      label: labelWithTooltip(t('Data Products Access Duration'), durationTooltip),
                      span: 2,
                      children: canEditAccess ? (
                          <AccessDurationSection
                              consumerType={AccessDurationConsumerType.DataProducts}
                              accessDurations={durationsFor(AccessDurationConsumerType.DataProducts)}
                              value={dataProductDuration}
                              onChange={(value) => {
                                  const previous = dataProductDuration;
                                  setDataProductDuration(value);
                                  saveAccessField({ data_product_access_duration_type: value }, () =>
                                      setDataProductDuration(previous),
                                  );
                              }}
                          />
                      ) : (
                          <Typography.Text>
                              {formatAccessDuration(accessDurations.data_product_access_duration, t)}
                          </Typography.Text>
                      ),
                  },
                  {
                      key: 'access-duration-explorations',
                      label: labelWithTooltip(t('Explorations Access Duration'), durationTooltip),
                      span: 2,
                      children: canEditAccess ? (
                          <AccessDurationSection
                              consumerType={AccessDurationConsumerType.Explorations}
                              accessDurations={durationsFor(AccessDurationConsumerType.Explorations)}
                              value={explorationDuration}
                              onChange={(value) => {
                                  const previous = explorationDuration;
                                  setExplorationDuration(value);
                                  saveAccessField({ exploration_access_duration_type: value }, () =>
                                      setExplorationDuration(previous),
                                  );
                              }}
                          />
                      ) : (
                          <Typography.Text>
                              {formatAccessDuration(accessDurations.exploration_access_duration, t)}
                          </Typography.Text>
                      ),
                  },
                  {
                      key: 'access-duration-identities',
                      label: labelWithTooltip(t('Users and groups Access Duration'), durationTooltip),
                      span: 2,
                      children: canEditAccess ? (
                          <AccessDurationSection
                              consumerType={AccessDurationConsumerType.Identities}
                              accessDurations={durationsFor(AccessDurationConsumerType.Identities)}
                              value={identityDuration}
                              onChange={(value) => {
                                  const previous = identityDuration;
                                  setIdentityDuration(value);
                                  saveAccessField({ identity_access_duration_type: value }, () =>
                                      setIdentityDuration(previous),
                                  );
                              }}
                          />
                      ) : (
                          <Typography.Text>
                              {formatAccessDuration(accessDurations.identity_access_duration, t)}
                          </Typography.Text>
                      ),
                  },
              ]
            : []),
        ...(outputPort.access_modes.length > 0
            ? [
                  {
                      key: 'access-modes',
                      label: t('Access modes'),
                      children: (
                          <Flex gap="small" wrap>
                              {outputPort.access_modes.map((accessMode) => (
                                  <AccessModeTag key={accessMode.id} accessMode={accessMode} />
                              ))}
                          </Flex>
                      ),
                  },
              ]
            : []),
    ];

    return (
        <Flex vertical gap="medium">
            <Title level={5} style={{ margin: 0 }}>
                {t('Access Settings')}
            </Title>
            <Divider style={{ margin: 0 }} />
            <Descriptions
                column={2}
                size="small"
                items={items}
                bordered
                styles={{ label: { color: token.colorTextSecondary, width: DESCRIPTIONS_LABEL_WIDTH } }}
            />

            <Title level={5} style={{ margin: 0 }}>
                {t('Custom Settings')}
            </Title>
            <Divider style={{ margin: 0 }} />
            <DataProductSettings id={outputPortId} scope="dataset" dataProductId={dataProductId} />
        </Flex>
    );
}
