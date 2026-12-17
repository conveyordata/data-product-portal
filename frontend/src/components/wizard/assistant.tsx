import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AssistantDrawer, DRAWER_WIDTH } from '@/components/wizard/assistant-drawer.tsx';
import { LivingPortal, type LivingPortalHandle } from '@/components/wizard/living-portal/living-portal.tsx';

const GREETED = 'portal-greeted';

export function Assistant() {
    const { t } = useTranslation();
    const [isOpen, setIsOpen] = useState(false);
    const [width, setWidth] = useState(DRAWER_WIDTH);
    const [isBusy, setIsBusy] = useState(false);
    const portal = useRef<LivingPortalHandle>(null);

    useEffect(() => {
        if (sessionStorage.getItem(GREETED)) return;
        const timer = setTimeout(() => {
            sessionStorage.setItem(GREETED, 'true');
            portal.current?.speak(
                new Date().getMonth() === 11
                    ? t('Happy holidays from the Data Product Portal. Need help before the break?')
                    : t('Hi! Need a hand? Ask me anything about the portal.'),
            );
        }, 1200);
        return () => clearTimeout(timer);
    }, [t]);

    return (
        <>
            <LivingPortal
                ref={portal}
                open={isOpen}
                onToggle={() => setIsOpen((open) => !open)}
                perchWidth={width}
                busy={isOpen && isBusy}
            />
            <AssistantDrawer
                title={t('Ask the Portal AI')}
                open={isOpen}
                onClose={() => setIsOpen(false)}
                width={width}
                onResize={setWidth}
                onLoadingChange={setIsBusy}
            />
        </>
    );
}
