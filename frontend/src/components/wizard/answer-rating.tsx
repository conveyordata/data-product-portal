import { Button, Flex, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useRateAssistantAnswerMutation } from '@/store/api/services/generated/assistantApi.ts';

type Props = {
    id: string;
};

export function AnswerRating({ id }: Props) {
    const { t } = useTranslation();
    const [rateAnswer, { isLoading, isSuccess }] = useRateAssistantAnswerMutation();

    if (isSuccess) {
        return <Typography.Text type="secondary">{t('Thanks for your feedback')}</Typography.Text>;
    }

    const rate = (helpful: boolean) => rateAnswer({ id, rateAssistantAnswerRequest: { helpful } });

    return (
        <Flex align="center">
            <Typography.Text type="secondary">{t('Was this helpful?')}</Typography.Text>
            <Button type="link" size="small" disabled={isLoading} onClick={() => rate(true)}>
                {t('Yes')}
            </Button>
            <Button type="link" size="small" disabled={isLoading} onClick={() => rate(false)}>
                {t('No')}
            </Button>
        </Flex>
    );
}
