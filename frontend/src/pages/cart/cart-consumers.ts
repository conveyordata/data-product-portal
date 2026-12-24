import type { TFunction } from 'i18next';
import {
    AllowedConsumers,
    type GetOutputPortsResponseItem,
    OutputPortAccessFunction,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { DataProductChoiceOptions } from '@/store/features/cart/cart-slice.ts';

export enum NotAllowedReason {
    InviteOnly = 'INVITE_ONLY',
    Identities = 'IDENTITIES',
    DataProducts = 'DATA_PRODUCTS',
}

export function getNotAllowedReason(
    choice: DataProductChoiceOptions,
    outputPort: GetOutputPortsResponseItem,
    allowedConsumers: AllowedConsumers | undefined,
): NotAllowedReason | undefined {
    if (choice === DataProductChoiceOptions.identity) {
        if (outputPort.access_type.access_function === OutputPortAccessFunction.Private) {
            return NotAllowedReason.InviteOnly;
        }
        return !allowedConsumers || [AllowedConsumers.All, AllowedConsumers.Identities].includes(allowedConsumers)
            ? undefined
            : NotAllowedReason.Identities;
    }
    return !allowedConsumers ||
        [AllowedConsumers.All, AllowedConsumers.DataProductsAndExplorations].includes(allowedConsumers)
        ? undefined
        : NotAllowedReason.DataProducts;
}

export function outputPortNotAllowedText(t: TFunction, reason: NotAllowedReason): string {
    switch (reason) {
        case NotAllowedReason.InviteOnly:
            return t('Only the owner can grant users and groups access to this Invite only Output Port');
        case NotAllowedReason.Identities:
            return t("This Output Port doesn't allow users and groups");
        case NotAllowedReason.DataProducts:
            return t("This Output Port doesn't allow Data Products and Explorations");
    }
}

export function cartNotAllowedText(t: TFunction, reason: NotAllowedReason): string {
    switch (reason) {
        case NotAllowedReason.InviteOnly:
            return t(
                'Your cart only has Invite only Output Ports, where only the owner can grant users and groups access',
            );
        case NotAllowedReason.Identities:
            return t("Your cart only has Output Ports that don't allow users and groups");
        case NotAllowedReason.DataProducts:
            return t("Your cart only has Output Ports that don't allow Data Products and Explorations");
    }
}
