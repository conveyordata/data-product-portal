import { Form, type FormInstance } from 'antd';
import type { TFunction } from 'i18next';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import {
    AuthorizationAction as DomainsApiAction,
    type GetDomainsItem,
    useGetDomainsQuery,
} from '@/store/api/services/generated/configurationDomainsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';

export type CreateAction =
    | AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT
    | AuthorizationAction.DOMAIN__CREATE_EXPLORATION;

const CREATE_ACTIONS: Record<CreateAction, { apiAction: DomainsApiAction; blockedReason: (t: TFunction) => string }> = {
    [AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT]: {
        apiAction: DomainsApiAction.$102,
        blockedReason: (t) => t("You can't create Data Products in any Domain. Ask the Owner of a Domain for access."),
    },
    [AuthorizationAction.DOMAIN__CREATE_EXPLORATION]: {
        apiAction: DomainsApiAction.$108,
        blockedReason: (t) => t("You can't create Explorations in any Domain. Ask the Owner of a Domain for access."),
    },
};

export function useDomainsAllowing(action: CreateAction) {
    const { t } = useTranslation();
    const { apiAction, blockedReason } = CREATE_ACTIONS[action];
    const { currentData, isFetching, isError } = useGetDomainsQuery(apiAction);
    const domains = currentData?.domains;
    const noneAllowed = domains?.length === 0;
    const { currentData: allDomains, isError: isAllDomainsError } = useGetDomainsQuery(undefined, {
        skip: !noneAllowed,
    });

    return {
        domains,
        isFetching,
        canCreate: (domains?.length ?? 0) > 0,
        blockedReason:
            isError || isAllDomainsError
                ? t('The Domains could not be loaded. Reload the page to try again.')
                : !noneAllowed || !allDomains
                  ? undefined
                  : allDomains.domains.length === 0
                    ? t('There are no Domains yet. An admin can create one in Settings.')
                    : blockedReason(t),
    };
}

export function useAllowedDomainSelection(form: FormInstance, domains: GetDomainsItem[] | undefined) {
    const selected = Form.useWatch('domain_id', form);

    useEffect(() => {
        if (!domains || domains.some((domain) => domain.id === selected)) {
            return;
        }
        form.setFieldValue('domain_id', domains.length === 1 ? domains[0].id : undefined);
    }, [domains, selected, form]);
}
