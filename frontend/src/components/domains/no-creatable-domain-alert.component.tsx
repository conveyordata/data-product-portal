import { Alert, Form } from 'antd';
import { type CreateAction, useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';

type Props = {
    action: CreateAction;
};

export function NoCreatableDomainAlert({ action }: Props) {
    const { blockedReason } = useDomainsAllowing(action);
    if (!blockedReason) {
        return null;
    }
    return (
        <Form.Item>
            <Alert type="info" showIcon title={blockedReason} />
        </Form.Item>
    );
}
