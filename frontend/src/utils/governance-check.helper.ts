import type { TFunction } from 'i18next';
import { CheckKey } from '@/store/api/services/generated/dataProductsApi.ts';

export const SUPPORTED_GOVERNANCE_REVISIONS = [1];

export type GovernanceCheckLabels = {
    title: string;
    description: string;
    inapplicable?: string;
    progress?: (observed: number, eligible: number) => string;
};

export function getGovernanceCheckLabels(
    t: TFunction,
    revision: number,
    checkKey: CheckKey,
): GovernanceCheckLabels | undefined {
    if (!SUPPORTED_GOVERNANCE_REVISIONS.includes(revision)) return undefined;
    switch (checkKey) {
        case CheckKey.Description:
            return { title: t('Description'), description: t('The Data Product has a non-empty description.') };
        case CheckKey.DataProductAbout:
            return { title: t('About'), description: t('The About page of the Data Product has content.') };
        case CheckKey.PublishedOutputPort:
            return {
                title: t('Published Output Port'),
                description: t('The Data Product has at least one active Output Port.'),
            };
        case CheckKey.ReportedQuality:
            return {
                title: t('Reported quality'),
                description: t('Active Output Ports pass when their latest reported quality status is success.'),
                inapplicable: t('There are no active Output Ports to assess.'),
                progress: (observed, eligible) =>
                    t('{{observed}} of {{eligible}} Output Ports have passing reports.', { observed, eligible }),
            };
    }
}
