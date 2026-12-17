import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AssistantDrawer, DRAWER_WIDTH } from '@/components/wizard/assistant-drawer.tsx';
import { LivingPortal } from '@/components/wizard/living-portal/living-portal.tsx';

export function Assistant() {
    const { t } = useTranslation();
    const [isOpen, setIsOpen] = useState(false);
    const [width, setWidth] = useState(DRAWER_WIDTH);
    const [isBusy, setIsBusy] = useState(false);

    return (
        <>
            <LivingPortal
                open={isOpen}
                onToggle={() => setIsOpen((open) => !open)}
                perchWidth={width}
                busy={isOpen && isBusy}
            />
            <AssistantDrawer
                title={t('Portal')}
                open={isOpen}
                onClose={() => setIsOpen(false)}
                width={width}
                onResize={setWidth}
                onLoadingChange={setIsBusy}
            />
        </>
    );
}
