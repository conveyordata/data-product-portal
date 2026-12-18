import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AssistantDrawer, DRAWER_WIDTH } from '@/components/wizard/assistant-drawer.tsx';
import { HatType, useHat } from '@/components/wizard/living-portal/hats.tsx';
import { LivingPortal, type LivingPortalHandle } from '@/components/wizard/living-portal/living-portal.tsx';

const GREETED = 'portal-greeted';

export function Assistant() {
    const { t } = useTranslation();
    const [isOpen, setIsOpen] = useState(false);
    const [width, setWidth] = useState(DRAWER_WIDTH);
    const [isBusy, setIsBusy] = useState(false);
    const [hat, setHat] = useHat();
    const portal = useRef<LivingPortalHandle>(null);
    const hatLines: Record<HatType, string> = {
        [HatType.None]: t('Ahh, a fresh breeze. Just me and my sparkle.'),
        [HatType.Christmas]: t('Ho ho ho! Have your Output Ports been nice this year?'),
        [HatType.Builder]: t("Safety first! Let's build a Data Product together."),
        [HatType.Sun]: t('Sunshine! Perfect weather for some fresh data.'),
        [HatType.Wizard]: t('Abracadabra! May your queries run swift and your schemas never break.'),
        [HatType.TopHat]: t('Good day! May I interest you in a finely curated Output Port?'),
        [HatType.Crown]: t('By royal decree, every Data Product shall have an owner!'),
        [HatType.Cowboy]: t("Howdy, partner! Let's wrangle us some data."),
        [HatType.Chef]: t("Today's special: a freshly prepared Data Product with a side of Output Ports."),
        [HatType.Pirate]: t('Arr! The treasure be buried in the Output Ports, matey!'),
        [HatType.Viking]: t('To the data lake! We sail at dawn!'),
        [HatType.PropellerBeanie]: t('Wheee! Thinking at full speed.'),
        [HatType.GraduationCap]: t('I have a degree in Data Products. Ask me anything.'),
        [HatType.Wig]: t('Order, order! The court of Data Governance is now in session.'),
        [HatType.ClownWig]: t('Honk honk! Data is serious business, but I am not.'),
    };
    const changeHat = (value: HatType) => {
        setHat(value);
        portal.current?.speak(hatLines[value], false);
    };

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
                hat={hat}
            />
            <AssistantDrawer
                title={t('Ask the Portal AI')}
                open={isOpen}
                onClose={() => setIsOpen(false)}
                width={width}
                onResize={setWidth}
                onLoadingChange={setIsBusy}
                hat={hat}
                onHatChange={changeHat}
            />
        </>
    );
}
