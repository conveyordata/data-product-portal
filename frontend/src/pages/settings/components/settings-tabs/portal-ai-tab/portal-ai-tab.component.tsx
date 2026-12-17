import { SaveOutlined } from '@ant-design/icons';
import { Button, Flex, Form, Input, Skeleton, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import {
    type AssistantSettings,
    useGetAssistantSettingsQuery,
    useUpdateAssistantSettingsMutation,
} from '@/store/api/services/generated/assistantApi.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

export function PortalAiTab() {
    const { t } = useTranslation();
    const { data } = useGetAssistantSettingsQuery();
    const [updateSettings, { isLoading }] = useUpdateAssistantSettingsMutation();

    if (!data) {
        return <Skeleton active />;
    }

    const onFinish = async (values: AssistantSettings) => {
        try {
            await updateSettings(values).unwrap();
            dispatchMessage({ content: t('Settings updated successfully'), type: 'success' });
        } catch {
            dispatchMessage({ content: t('Failed to update settings'), type: 'error' });
        }
    };

    return (
        <Flex vertical gap="middle">
            <Typography.Title level={3}>{t('Organisation context')}</Typography.Title>
            <Typography.Paragraph type="secondary">
                {t(
                    'Tell the Portal AI about your organisation: who you are, how teams work with data, and who to ask for help. Write it in Markdown. The Portal AI reads it with every question.',
                )}
            </Typography.Paragraph>
            <Form<AssistantSettings> layout="vertical" initialValues={data} onFinish={onFinish}>
                <Form.Item name="organisation_context" label={t('Context for the Portal AI')}>
                    <Input.TextArea autoSize={{ minRows: 12, maxRows: 30 }} maxLength={20000} showCount />
                </Form.Item>
                <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={isLoading}>
                    {t('Save')}
                </Button>
            </Form>
        </Flex>
    );
}
