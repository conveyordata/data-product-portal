import { Button, Card, Form, Radio, Select, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import {
    DataProductSelectFormItem,
    ExplorationSelectFormItem,
} from '@/pages/cart/components/consumer-select-form-item.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { TabKeys as DataProductTabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import { ExplorationTabKeys } from '@/pages/exploration/exploration-tab-keys.ts';
import type { AssistantAction } from '@/store/api/services/generated/assistantApi.ts';
import { useRequestInputPortsForDataProductMutation } from '@/store/api/services/generated/dataProductsApi.ts';
import { useRequestInputPortsForExplorationMutation } from '@/store/api/services/generated/explorationsApi.ts';
import { createDataProductIdPath, createExplorationIdPath } from '@/types/navigation.ts';

type Consumer = 'data-product' | 'exploration';

type FormData = {
    consumerId: string;
    accessModes?: Record<string, string>;
    justification: string;
};

export function AccessRequestCard({ actions }: { actions: AssistantAction[] }) {
    const { t } = useTranslation();
    const [form] = Form.useForm<FormData>();
    const [consumer, setConsumer] = useState<Consumer>('data-product');
    const [requested, setRequested] = useState<string>();
    const [requestForDataProduct, dataProductRequest] = useRequestInputPortsForDataProductMutation();
    const [requestForExploration, explorationRequest] = useRequestInputPortsForExplorationMutation();
    const taken = ({ data_product_id, linked_consumer_ids = [] }: AssistantAction, id: string) =>
        data_product_id === id || linked_consumer_ids.includes(id);
    const exclude = [
        ...new Set(
            actions.flatMap(({ data_product_id, linked_consumer_ids = [] }) => [
                ...(data_product_id ? [data_product_id] : []),
                ...linked_consumer_ids,
            ]),
        ),
    ].filter((id) => actions.every((action) => taken(action, id)));

    const onFinish = async ({ consumerId, accessModes, justification }: FormData) => {
        const request = {
            output_ports: actions
                .filter((action) => !taken(action, consumerId))
                .map(({ output_port_id }) => ({
                    output_port_id: output_port_id ?? '',
                    access_mode_id: accessModes?.[output_port_id ?? ''],
                })),
            justification,
        };
        if (consumer === 'data-product') {
            const result = await requestForDataProduct({
                id: consumerId,
                requestInputPortsForDataProductRequest: request,
            });
            if (!result.error) setRequested(createDataProductIdPath(consumerId, DataProductTabKeys.InputPorts));
        } else {
            const result = await requestForExploration({
                id: consumerId,
                requestInputPortsForExplorationRequest: request,
            });
            if (!result.error) setRequested(createExplorationIdPath(consumerId, ExplorationTabKeys.InputPorts));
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
                <Form<FormData> form={form} layout="vertical" onFinish={onFinish} requiredMark={false}>
                    <Form.Item label={t('What do you need it for?')}>
                        <Radio.Group
                            optionType="button"
                            value={consumer}
                            onChange={({ target }) => {
                                setConsumer(target.value);
                                form.resetFields(['consumerId']);
                            }}
                            options={[
                                { value: 'data-product', label: t('A Data Product') },
                                { value: 'exploration', label: t('An Exploration') },
                            ]}
                        />
                    </Form.Item>
                    {consumer === 'data-product' ? (
                        <DataProductSelectFormItem name="consumerId" exclude={exclude} />
                    ) : (
                        <ExplorationSelectFormItem name="consumerId" exclude={exclude} />
                    )}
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
