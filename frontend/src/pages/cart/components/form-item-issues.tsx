import { Alert, Button } from 'antd';
import { t } from 'i18next';
import { useAppDispatch } from '@/store';
import { AssignmentFilter, useGetOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { removeOutputPortFromCart } from '@/store/features/cart/cart-slice.ts';

type Props = {
    submitFormIssues: { key: string; value: string; outputPortIds?: string[] }[];
};

export const FormIssues = ({ submitFormIssues }: Props) => {
    const dispatch = useAppDispatch();
    const { data: { output_ports: outputPorts = [] } = {} } = useGetOutputPortsQuery(AssignmentFilter.All);
    if (!submitFormIssues.length) {
        return null;
    }
    const removableIds = submitFormIssues.flatMap(({ outputPortIds = [] }) => outputPortIds);
    const removeFromCart = () => {
        for (const outputPortId of removableIds) {
            dispatch(removeOutputPortFromCart({ outputPortId }));
        }
    };
    return (
        <Alert
            title={t('Cannot submit request')}
            description={
                <ul style={{ margin: 0, paddingLeft: 20 }}>
                    {submitFormIssues.map((reason) => (
                        <li key={reason.key}>
                            {reason.value}
                            {reason.outputPortIds && (
                                <ul style={{ margin: 0, paddingLeft: 20 }}>
                                    {outputPorts
                                        .filter(({ id }) => reason.outputPortIds?.includes(id))
                                        .map(({ id, name }) => (
                                            <li key={id}>{name}</li>
                                        ))}
                                </ul>
                            )}
                        </li>
                    ))}
                </ul>
            }
            action={
                removableIds.length > 0 && (
                    <Button type="primary" size="small" onClick={removeFromCart}>
                        {t('Remove from cart')}
                    </Button>
                )
            }
            type="info"
            showIcon
            style={{ marginBottom: 16 }}
            styles={{ actions: { alignSelf: 'center' } }}
        />
    );
};
