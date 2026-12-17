import { Collapse, Typography } from 'antd';
import type { AssistantStep } from '@/store/api/services/generated/assistantApi.ts';

export function AssistantSteps({ steps }: { steps: AssistantStep[] }) {
    return (
        <Collapse
            ghost
            size="small"
            items={steps.map(({ title, detail }, index) => ({
                key: index,
                label: <Typography.Text type="secondary">{title}</Typography.Text>,
                showArrow: Boolean(detail),
                collapsible: detail ? undefined : 'disabled',
                children: (
                    <Typography.Text type="secondary" style={{ whiteSpace: 'pre-wrap' }}>
                        {detail}
                    </Typography.Text>
                ),
            }))}
        />
    );
}
