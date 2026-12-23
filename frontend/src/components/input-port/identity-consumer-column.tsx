import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import type { IdentityGet } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

type Props = {
    identity: IdentityGet;
};

export function IdentityConsumerColumn({ identity }: Props) {
    return (
        <TableCellAvatar
            title={identity.type === 'user' ? `${identity.first_name} ${identity.last_name}` : identity.display_name}
        />
    );
}
