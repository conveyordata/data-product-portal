import type { Node, NodeProps, Position } from '@xyflow/react';
import type { ReactNode } from 'react';
import dataProductOutlineIcon from '@/assets/icons/outline-icons/data-product-outline-icon.svg?react';

import { BaseNode } from '@/components/charts/custom-nodes/base-node/base-node.tsx';
import type { DataProductRoleAssignment } from '@/types/roles';

type DataProductNodeProps = Node<{
    id: string;
    name: string;
    isMainNode?: boolean;
    nodeToolbarActions?: ReactNode;
    targetHandlePosition?: Position;
    sourceHandlePosition?: Position;
    isActive?: boolean;
    domain?: string;
    assignments?: DataProductRoleAssignment[];
    description?: string;
    centeredHandles?: boolean;
    onClick?: () => void;
}>;

export function DataProductNode({
    data: {
        name,
        id,
        isMainNode,
        nodeToolbarActions,
        targetHandlePosition,
        sourceHandlePosition,
        isActive,
        domain,
        assignments,
        description,
        centeredHandles,
        onClick,
    },
    ...props
}: NodeProps<DataProductNodeProps>) {
    return (
        <BaseNode
            data={{
                name,
                id,
                isMainNode,
                icon: dataProductOutlineIcon,
                borderType: 'none',
                nodeToolbarActions,
                sourceHandlePosition,
                targetHandlePosition,
                isActive,
                domain,
                assignments,
                description,
                centeredHandles,
                onClick,
            }}
            {...props}
        />
    );
}
