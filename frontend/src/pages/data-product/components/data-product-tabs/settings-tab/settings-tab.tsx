import { Flex } from 'antd';
import { DataProductSettings } from '@/components/data-products/data-product-settings/data-product-settings.component';
import { MachineUsers } from './machine-users.component';

type Props = {
    dataProductId: string;
};

export function SettingsTab({ dataProductId }: Props) {
    return (
        <Flex vertical gap="large">
            <DataProductSettings id={dataProductId} scope="dataproduct" />
            <MachineUsers dataProductId={dataProductId} />
        </Flex>
    );
}
