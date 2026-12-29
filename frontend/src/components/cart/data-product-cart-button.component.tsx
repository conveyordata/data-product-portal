import { OutputPortsCartButton } from '@/components/cart/output-ports-cart-button.component.tsx';
import { useGetDataProductOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';

type Props = {
    dataProductId: string;
    dataProductName: string;
};

export function DataProductCartButton({ dataProductId, dataProductName }: Props) {
    const { data: { output_ports: outputPorts = [] } = {}, isLoading } =
        useGetDataProductOutputPortsQuery(dataProductId);

    return <OutputPortsCartButton outputPorts={outputPorts} dataProductName={dataProductName} isLoading={isLoading} />;
}
