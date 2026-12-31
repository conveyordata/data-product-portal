import { useTranslation } from 'react-i18next';
import { CancelRequestButton } from '@/components/input-port/cancel-request-button.tsx';
import { useCancelInputPortForDataProductMutation } from '@/store/api/services/generated/dataProductsApi.ts';
import { AbstractDataProductType } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { useCancelInputPortForExplorationMutation } from '@/store/api/services/generated/explorationsApi.ts';
import { useCancelInputPortForGroupMutation } from '@/store/api/services/generated/groupsApi.ts';
import { type UserInputPort, useCancelInputPortForUserMutation } from '@/store/api/services/generated/usersApi.ts';

type Props = {
    inputPort: UserInputPort;
};

export function CancelMyRequest({ inputPort }: Props) {
    const { t } = useTranslation();
    const [cancelForDataProduct] = useCancelInputPortForDataProductMutation();
    const [cancelForExploration] = useCancelInputPortForExplorationMutation();
    const [cancelForUser] = useCancelInputPortForUserMutation();
    const [cancelForGroup] = useCancelInputPortForGroupMutation();

    const handleCancel = () => {
        const { consuming_identity: identity, consuming_abstract_data_product: consumer } = inputPort;
        const id = inputPort.consuming_identity_id ?? inputPort.consuming_abstract_data_product_id ?? '';
        const request = { id, outputPortId: inputPort.output_port_id };
        if (identity) {
            return identity.type === 'group' ? cancelForGroup(request).unwrap() : cancelForUser(request).unwrap();
        }
        return consumer?.abstract_data_product_type === AbstractDataProductType.Explorations
            ? cancelForExploration(request).unwrap()
            : cancelForDataProduct(request).unwrap();
    };

    return (
        <CancelRequestButton label={t('Cancel')} outputPortName={inputPort.output_port.name} onCancel={handleCancel} />
    );
}
