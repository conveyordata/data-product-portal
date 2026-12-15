import type { TFunction } from 'i18next';

export function getGovernanceCheckLabels(t: TFunction, revision: number, checkKey: string) {
    if (revision === 1) {
        switch (checkKey) {
            case 'description':
                return { title: t('Description'), description: t('A description is present.') };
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
    }
    throw new Error(`Unknown governance check ${checkKey} for assessment revision ${revision}`);
}
