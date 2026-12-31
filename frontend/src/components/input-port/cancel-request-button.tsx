import { Button, Popconfirm } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { dispatchMessage } from '@/utils/feedback.ts';

type Props = {
    label: string;
    outputPortName: string;
    onCancel: () => Promise<unknown>;
    disabled?: boolean;
};

export function CancelRequestButton({ label, outputPortName: name, onCancel, disabled }: Props) {
    const { t } = useTranslation();
    const [loading, setLoading] = useState(false);

    const handleConfirm = async () => {
        try {
            setLoading(true);
            await onCancel();
            dispatchMessage({
                content: t('Request to link Output Port {{name}} has been cancelled', { name }),
                type: 'success',
            });
        } catch {
            dispatchMessage({
                content: t('Failed to cancel the request to link Output Port {{name}}', { name }),
                type: 'error',
            });
        } finally {
            setLoading(false);
        }
    };

    return (
        <Popconfirm
            title={t('Cancel Request')}
            description={t('Are you sure you want to cancel the request to link {{name}}?', { name })}
            onConfirm={handleConfirm}
            placement="leftTop"
            okText={t('Yes')}
            cancelText={t('No')}
            okButtonProps={{ loading }}
            autoAdjustOverflow={true}
        >
            <Button loading={loading} disabled={disabled} type="link">
                {label}
            </Button>
        </Popconfirm>
    );
}
