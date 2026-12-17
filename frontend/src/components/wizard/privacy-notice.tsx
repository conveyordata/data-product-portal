import { Button, Flex, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useGiveAssistantConsentMutation } from '@/store/api/services/generated/assistantApi.ts';

type Props = {
    recipient: string;
};

export function PrivacyNotice({ recipient }: Props) {
    const { t } = useTranslation();
    const [giveConsent, { isLoading }] = useGiveAssistantConsentMutation();

    return (
        <Flex vertical gap="middle" align="start">
            <Typography.Text strong>{t('Before you start')}</Typography.Text>
            <Typography.Text>
                {t('Your questions are sent to an AI model: {{recipient}}.', { recipient })}
            </Typography.Text>
            <Typography.Text>
                {t(
                    'It receives your questions, the page you are on and what the assistant looks up for you. That can include names and email addresses, your roles and requests, and details of everything you can see in the portal.',
                )}
            </Typography.Text>
            <Typography.Text>
                {t(
                    'Do not enter personal or confidential information. Answers can be wrong, so check them before you act on them.',
                )}
            </Typography.Text>
            <Typography.Text>
                {t(
                    'The portal stores when you ask and how much the model is used. It only keeps your questions and its answers when an administrator turns on tracing to troubleshoot the assistant.',
                )}
            </Typography.Text>
            <Typography.Link
                href="https://docs.dataproductportal.com/docs/user-guide/assistant#privacy"
                target="_blank"
                rel="noopener noreferrer"
            >
                {t('Read more')}
            </Typography.Link>
            <Button type="primary" loading={isLoading} onClick={() => giveConsent({ recipient })}>
                {t('I agree')}
            </Button>
        </Flex>
    );
}
