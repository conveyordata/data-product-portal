import { getApiErrorDetail } from '@/store/common/errors.ts';

export const INCOMPATIBLE_ACCESS_MODES_ERROR_DETAIL =
    'Access modes of technical asset are incompatible with access modes of output port';
export const TECHNICAL_ASSET_ALLOWS_NO_CONSUMERS_ERROR_DETAIL =
    'Technical assets of this type allow no consumers and cannot be linked to an Output Port';
export const USER_DEACTIVATED_ERROR_DETAIL = 'User is deactivated, contact a Portal admin';
export function isUserDeactivatedError(error: unknown): boolean {
    return getApiErrorDetail(error) === USER_DEACTIVATED_ERROR_DETAIL;
}

export function isTechnicalAssetAllowsNoConsumersError(error: unknown): boolean {
    return getApiErrorDetail(error) === TECHNICAL_ASSET_ALLOWS_NO_CONSUMERS_ERROR_DETAIL;
}

const CONSUMERS_CUT_OFF_MESSAGE = 'This would cut off current consumers';

export function getConsumersCutOffDetail(error: unknown): string | undefined {
    const detail = getApiErrorDetail(error);
    return detail?.startsWith(CONSUMERS_CUT_OFF_MESSAGE) ? detail : undefined;
}

export function isIncompatibleAccessModesError(error: unknown): boolean {
    return getApiErrorDetail(error) === INCOMPATIBLE_ACCESS_MODES_ERROR_DETAIL;
}
