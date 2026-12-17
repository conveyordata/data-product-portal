import { Button, Card, Form, Segmented, Select, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link } from 'react-router';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { TabKeys as DataProductTabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import { ExplorationTabKeys } from '@/pages/exploration/exploration-tab-keys.ts';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import type { AssistantAction } from '@/store/api/services/generated/assistantApi.ts';
import {
    AssignmentFilter,
    useGetDataProductsQuery,
    useRequestInputPortsForDataProductMutation,
} from '@/store/api/services/generated/dataProductsApi.ts';
import {
    useGetExplorationsQuery,
    useRequestInputPortsForExplorationMutation,
} from '@/store/api/services/generated/explorationsApi.ts';
import { createDataProductIdPath, createExplorationIdPath } from '@/types/navigation.ts';

type Consumer = 'data-product' | 'exploration';

type FormData = {
    consumerId: string;
    accessModes?: Record<string, string>;
    justification: string;
};

export function AccessRequestCard({ actions }: { actions: AssistantAction[] }) {
    const { t } = useTranslation();
    const currentUser = useSelector(selectCurrentUser);
    const [consumer, setConsumer] = useState<Consumer>('data-product');
    const [requested, setRequested] = useState<string>();
    const { data: { data_products: dataProducts = [] } = {} } = useGetDataProductsQuery(AssignmentFilter.OnlyAssigned, {
        skip: !currentUser?.id,
    });
    const { data: { explorations = [] } = {} } = useGetExplorationsQuery(currentUser?.id, {
        skip: !currentUser?.id,
    });
    const [requestForDataProduct, dataProductRequest] = useRequestInputPortsForDataProductMutation();
    const [requestForExploration, explorationRequest] = useRequestInputPortsForExplorationMutation();
    const options = (consumer === 'data-product' ? dataProducts : explorations)
        .filter(
            ({ id }) =>
                !actions.some((action) => action.data_product_id === id || action.linked_consumer_ids?.includes(id)),
        )
        .map(({ id, name }) => ({ value: id, label: name }));

    const onFinish = async ({ consumerId, accessModes, justification }: FormData) => {
        const request = {
            output_ports: actions.map(({ output_port_id }) => ({
                output_port_id: output_port_id ?? '',
                access_mode_id: accessModes?.[output_port_id ?? ''],
            })),
            justification,
        };
        if (consumer === 'data-product') {
            await requestForDataProduct({ id: consumerId, requestInputPortsForDataProductRequest: request }).unwrap();
            setRequested(createDataProductIdPath(consumerId, DataProductTabKeys.InputPorts));
        } else {
            await requestForExploration({ id: consumerId, requestInputPortsForExplorationRequest: request }).unwrap();
            setRequested(createExplorationIdPath(consumerId, ExplorationTabKeys.InputPorts));
        }
    };

    return (
        <Card
            size="small"
            title={t('Request access to {{name}}', { name: actions.map(({ title }) => title).join(', ') })}
        >
            {requested ? (
                <Typography.Text>
                    {t('Your request has been sent to the owners.')} <Link to={requested}>{t('Follow it up')}</Link>
                </Typography.Text>
            ) : (
                <Form<FormData> layout="vertical" onFinish={onFinish} requiredMark={false}>
                    <Form.Item label={t('What do you need it for?')}>
                        <Segmented<Consumer>
                            block
                            value={consumer}
                            onChange={setConsumer}
                            options={[
                                { value: 'data-product', label: t('A Data Product') },
                                { value: 'exploration', label: t('An Exploration') },
                            ]}
                        />
                    </Form.Item>
                    <Form.Item
                        name="consumerId"
                        label={consumer === 'data-product' ? t('Data Product') : t('Exploration')}
                        rules={[{ required: true, message: t('Choose what you need it for') }]}
                    >
                        <Select showSearch={{ optionFilterProp: 'label' }} options={options} />
                    </Form.Item>
                    {actions
                        .filter(({ access_modes }) => access_modes?.length)
                        .map(({ output_port_id, title, access_modes = [] }) => (
                            <Form.Item
                                key={output_port_id}
                                name={['accessModes', output_port_id ?? '']}
                                label={
                                    actions.length > 1
                                        ? t('Access mode for {{name}}', { name: title })
                                        : t('Access mode')
                                }
                                initialValue={access_modes.length === 1 ? access_modes[0].id : undefined}
                                rules={[{ required: true, message: t('Choose how you want to access the data') }]}
                            >
                                <Select options={access_modes.map(({ id, name }) => ({ value: id, label: name }))} />
                            </Form.Item>
                        ))}
                    <JustificationFormItem />
                    <Button
                        type="primary"
                        htmlType="submit"
                        loading={dataProductRequest.isLoading || explorationRequest.isLoading}
                    >
                        {t('Request access')}
                    </Button>
                </Form>
            )}
        </Card>
    );
}
