import type { TFunction } from 'i18next';

export const SUPPORTED_GOVERNANCE_REVISIONS = [1, 2];

export function getGovernanceCheckLabels(t: TFunction, revision: number, checkKey: string) {
    if (!SUPPORTED_GOVERNANCE_REVISIONS.includes(revision)) return undefined;
    switch (checkKey) {
        case 'description':
            return { title: t('Description'), description: t('A description is present.') };
        case 'about':
            return revision >= 2
                ? { title: t('About'), description: t('The About page of the Data Product has content.') }
                : undefined;
        case 'published_output_port':
            return {
                title: t('Published Output Port'),
                description: t('At least one Output Port is active.'),
            };
        case 'reported_quality':
            return {
                title: t('Reported quality'),
                description: t('The fraction of active Output Ports with successful quality reports.'),
            };
    }
    return undefined;
}

export function getGovernanceRevisionChange(t: TFunction, revision: number) {
    if (revision === 2) return t('The About check was added.');
    return undefined;
}
