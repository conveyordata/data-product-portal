import { ShoppingCartOutlined } from '@ant-design/icons';
import { Button, Flex, Modal, Radio, Space, Typography, theme } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { OutputPortOutlined } from '@/components/icons';
import { useAppDispatch } from '@/store';
import type { OutputPort } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { addOutputPortToCart } from '@/store/features/cart/cart-slice.ts';

type Props = {
    outputPort: OutputPort;
    onClose: () => void;
};

export function SelectAccessModeModal({ outputPort, onClose }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const dispatch = useAppDispatch();
    const [accessModeId, setAccessModeId] = useState(outputPort.access_modes[0]?.id);

    const confirm = () => {
        dispatch(addOutputPortToCart({ outputPortId: outputPort.id, accessModeId }));
        onClose();
    };

    return (
        <Modal
            open
            centered
            onCancel={onClose}
            title={
                <Space>
                    <OutputPortOutlined />
                    {outputPort.name}
                </Space>
            }
            footer={
                <Button type="primary" icon={<ShoppingCartOutlined />} onClick={confirm}>
                    {t('Add to cart')}
                </Button>
            }
        >
            <Flex vertical gap="small">
                <Typography.Text type="secondary">
                    {t('This Output Port can be used in more than one way. Pick the access mode you need.')}
                </Typography.Text>
                <Radio.Group value={accessModeId} onChange={(e) => setAccessModeId(e.target.value)}>
                    <Flex vertical gap="small">
                        {outputPort.access_modes.map((mode) => {
                            const isSelected = mode.id === accessModeId;
                            return (
                                <Radio
                                    key={mode.id}
                                    value={mode.id}
                                    style={{
                                        margin: 0,
                                        padding: token.paddingSM,
                                        border: `${token.lineWidth}px solid ${isSelected ? token.colorPrimaryBorder : token.colorBorderSecondary}`,
                                        borderRadius: token.borderRadiusLG,
                                        background: isSelected ? token.colorPrimaryBg : undefined,
                                    }}
                                >
                                    <Flex vertical>
                                        <Typography.Text strong>{mode.name}</Typography.Text>
                                        {mode.description && (
                                            <Typography.Text type="secondary">{mode.description}</Typography.Text>
                                        )}
                                    </Flex>
                                </Radio>
                            );
                        })}
                    </Flex>
                </Radio.Group>
            </Flex>
        </Modal>
    );
}
