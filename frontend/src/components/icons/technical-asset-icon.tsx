import type { ComponentType, SVGProps } from 'react';
import TechnicalAssetOutlineIcon from '@/assets/icons/outline-icons/technical-asset-outline-icon.svg?react';

type SvgIcon = ComponentType<SVGProps<SVGSVGElement> & { title?: string }>;

const icons = new Map<string, SvgIcon>();

export function getCubeIcon(typeName: string): SvgIcon {
    const cached = icons.get(typeName);
    if (cached) {
        return cached;
    }

    // biome-ignore lint/correctness/noComponentHookFactories: cached per type name above, so the component identity is stable
    function CubeIcon(props: SVGProps<SVGSVGElement>) {
        return <TechnicalAssetOutlineIcon title={typeName} {...props} />;
    }

    icons.set(typeName, CubeIcon);
    return CubeIcon;
}
