import type { TFunction } from 'i18next';
import {
    AllowedConsumers,
    type GetOutputPortsResponseItem,
    OutputPortAccessFunction,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { DataProductChoiceOptions } from '@/store/features/cart/cart-slice.ts';

enum NotAllowedReason {
    InviteOnly = 'INVITE_ONLY',
    InviteOnlyExploration = 'INVITE_ONLY_EXPLORATION',
    Identities = 'IDENTITIES',
    DataProducts = 'DATA_PRODUCTS',
}

function getNotAllowedReason(
    choice: DataProductChoiceOptions,
    outputPort: GetOutputPortsResponseItem,
): NotAllowedReason | undefined {
    const { allowed_consumers: allowedConsumers } = outputPort;
    if (choice === DataProductChoiceOptions.identity) {
        if (outputPort.access_type.access_function === OutputPortAccessFunction.Private) {
            return NotAllowedReason.InviteOnly;
        }
        return [AllowedConsumers.All, AllowedConsumers.Identities].includes(allowedConsumers)
            ? undefined
            : NotAllowedReason.Identities;
    }
    if (
        choice === DataProductChoiceOptions.exploration &&
        outputPort.access_type.access_function === OutputPortAccessFunction.Private
    ) {
        return NotAllowedReason.InviteOnlyExploration;
    }
    return [AllowedConsumers.All, AllowedConsumers.DataProductsAndExplorations].includes(allowedConsumers)
        ? undefined
        : NotAllowedReason.DataProducts;
}

function notAllowedText(t: TFunction, reason: NotAllowedReason, names: string): string {
    const options = { names, interpolation: { escapeValue: false } };
    switch (reason) {
        case NotAllowedReason.InviteOnly:
            return t(
                'Your cart has Invite only Output Ports, where only the owner can grant users and groups access: {{names}}.',
                options,
            );
        case NotAllowedReason.InviteOnlyExploration:
            return t("Your cart has Invite only Output Ports, which Explorations can't use: {{names}}.", options);
        case NotAllowedReason.Identities:
            return t("Your cart has Output Ports that don't allow users and groups: {{names}}.", options);
        case NotAllowedReason.DataProducts:
            return t("Your cart has Output Ports that don't allow Data Products and Explorations: {{names}}.", options);
    }
}

export function getCartNotAllowedText(
    t: TFunction,
    choice: DataProductChoiceOptions,
    outputPorts: GetOutputPortsResponseItem[],
): string | undefined {
    const texts = Object.values(NotAllowedReason).flatMap((reason) => {
        const names = outputPorts
            .filter((outputPort) => getNotAllowedReason(choice, outputPort) === reason)
            .map(({ name }) => name);
        return names.length > 0 ? [notAllowedText(t, reason, names.join(', '))] : [];
    });
    return texts.length > 0 ? texts.join(' ') : undefined;
}
