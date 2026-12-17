import { Button, Card, Flex, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import type { AssistantNavigationState } from '@/components/wizard/use-assistant-action.ts';
import { type AssistantAction, Kind } from '@/store/api/services/generated/assistantApi.ts';
import { addOutputPortToCart, selectCartOutputPorts } from '@/store/features/cart/cart-slice.ts';

export function ActionCard({ action }: { action: AssistantAction }) {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const dispatch = useDispatch();
    const cart = useSelector(selectCartOutputPorts);
    const filled = [
        [t('Name'), action.prefill?.name],
        [t('Description'), action.prefill?.description],
        [t('Title'), action.prefill?.title],
        [t('Message'), action.prefill?.message],
    ].filter(([, value]) => value);

    const open = () => {
        if (action.kind === Kind.RequestAccess && action.output_port_id) {
            const outputPortId = action.output_port_id;
            if (!cart.some((item) => item.outputPortId === outputPortId)) {
                dispatch(addOutputPortToCart({ outputPortId }));
            }
        }
        navigate(action.path, { state: { assistant: action } satisfies AssistantNavigationState });
    };

    return (
        <Card size="small" title={action.title}>
            <Flex vertical gap="small" align="start">
                {filled.map(([label, value]) => (
                    <Typography.Text key={label}>
                        <Typography.Text type="secondary">{label}: </Typography.Text>
                        {value}
                    </Typography.Text>
                ))}
                <Button type="primary" onClick={open}>
                    {action.kind === Kind.RequestAccess
                        ? t('Open the cart')
                        : action.kind === Kind.ReviewRequest
                          ? t('Open the request')
                          : action.kind === Kind.JoinTeam
                            ? t('Join Team')
                            : t('Open the form')}
                </Button>
            </Flex>
        </Card>
    );
}
