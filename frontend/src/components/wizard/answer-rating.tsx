import { usePostHog } from '@posthog/react';
import { Button, ConfigProvider, Flex, Form, Input, Select, Typography, theme } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { AssistantRatingReason, useRateAssistantAnswerMutation } from '@/store/api/services/generated/assistantApi.ts';
import { datamindedThemeConfig } from '@/theme/antd-theme.ts';

const light = theme.getDesignToken(datamindedThemeConfig);

type Props = {
    id: string;
    model?: string;
};

type Feedback = {
    reason: AssistantRatingReason;
    comment?: string;
};

export function AnswerRating({ id, model }: Props) {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const [rateAnswer, { isLoading, isSuccess }] = useRateAssistantAnswerMutation();
    const [askWhy, setAskWhy] = useState(false);
    const formRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (askWhy) formRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' });
    }, [askWhy]);

    if (isSuccess) {
        return <Typography.Text type="secondary">{t('Thanks for your feedback')}</Typography.Text>;
    }

    const rate = (helpful: boolean, feedback?: Feedback) => {
        posthog.capture(PosthogEvents.ASSISTANT_ANSWER_RATED, {
            helpful,
            reason: feedback?.reason,
            model,
            questionId: id,
        });
        return rateAnswer({ id, rateAssistantAnswerRequest: { helpful, ...feedback } });
    };

    if (askWhy) {
        return (
            <ConfigProvider theme={{ token: light }}>
                <div
                    ref={formRef}
                    style={{
                        background: light.colorBgContainer,
                        borderRadius: light.borderRadiusLG,
                        padding: light.padding,
                    }}
                >
                    <Form<Feedback>
                        layout="vertical"
                        requiredMark={false}
                        onFinish={(feedback) => rate(false, feedback)}
                    >
                        <Form.Item
                            name="reason"
                            label={t('What was wrong?')}
                            rules={[{ required: true, message: t('Choose what was wrong') }]}
                        >
                            <Select
                                placeholder={t('Choose what was wrong')}
                                options={[
                                    { value: AssistantRatingReason.Wrong, label: t('Wrong or outdated') },
                                    { value: AssistantRatingReason.OffTopic, label: t("Didn't answer my question") },
                                    { value: AssistantRatingReason.NoSource, label: t('No link or source') },
                                    { value: AssistantRatingReason.Unclear, label: t('Too long or unclear') },
                                    { value: AssistantRatingReason.Other, label: t('Other') },
                                ]}
                            />
                        </Form.Item>
                        <Form.Item name="comment" label={t('Anything else? (optional)')}>
                            <Input.TextArea maxLength={1000} rows={3} />
                        </Form.Item>
                        <Typography.Paragraph type="secondary">
                            {t('Your question and this answer are kept with your feedback to improve the assistant.')}
                        </Typography.Paragraph>
                        <Flex gap="small">
                            <Button type="primary" htmlType="submit" loading={isLoading}>
                                {t('Send feedback')}
                            </Button>
                            <Button onClick={() => setAskWhy(false)}>{t('Cancel')}</Button>
                        </Flex>
                    </Form>
                </div>
            </ConfigProvider>
        );
    }

    return (
        <Flex align="center">
            <Typography.Text type="secondary">{t('Was this helpful?')}</Typography.Text>
            <Button type="link" size="small" disabled={isLoading} onClick={() => rate(true)}>
                {t('Yes')}
            </Button>
            <Button type="link" size="small" disabled={isLoading} onClick={() => setAskWhy(true)}>
                {t('No')}
            </Button>
        </Flex>
    );
}
