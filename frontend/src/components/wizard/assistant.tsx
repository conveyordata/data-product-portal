import { Button, Flex, theme } from 'antd';
import { lazy, Suspense, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AssistantCharacter } from '@/components/wizard/assistant-character.ts';
import { AssistantDrawer } from '@/components/wizard/assistant-drawer.tsx';

const AnimatedWizard = lazy(() => import('@/components/wizard/wizard.tsx'));

const CHARACTER_STORAGE_KEY = 'assistantCharacter';
const WIZARD_SIZE = 120;

export function Assistant() {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const [isOpen, setIsOpen] = useState(false);
    const [isSwitchVisible, setIsSwitchVisible] = useState(false);
    const [character, setCharacter] = useState(
        localStorage.getItem(CHARACTER_STORAGE_KEY) === AssistantCharacter.Wizard
            ? AssistantCharacter.Wizard
            : AssistantCharacter.Witch,
    );
    const isWitch = character === AssistantCharacter.Witch;
    const title = isWitch ? t('Ask the witch') : t('Ask the wizard');

    const switchCharacter = () => {
        const next = isWitch ? AssistantCharacter.Wizard : AssistantCharacter.Witch;
        localStorage.setItem(CHARACTER_STORAGE_KEY, next);
        setCharacter(next);
    };

    return (
        <Flex
            vertical
            align="center"
            style={{ position: 'fixed', right: token.marginLG, bottom: token.marginLG, zIndex: token.zIndexBase + 10 }}
        >
            <Suspense fallback={null}>
                <AnimatedWizard
                    size={WIZARD_SIZE}
                    character={character}
                    label={title}
                    onClick={() => setIsOpen(true)}
                />
            </Suspense>
            <Flex
                justify="center"
                style={{ width: '100%' }}
                onMouseEnter={() => setIsSwitchVisible(true)}
                onMouseLeave={() => setIsSwitchVisible(false)}
                onFocus={() => setIsSwitchVisible(true)}
                onBlur={() => setIsSwitchVisible(false)}
            >
                <Button size="small" onClick={switchCharacter} style={{ opacity: isSwitchVisible ? 1 : 0 }}>
                    {isWitch ? t('Switch to wizard') : t('Switch to witch')}
                </Button>
            </Flex>
            <AssistantDrawer title={title} open={isOpen} onClose={() => setIsOpen(false)} />
        </Flex>
    );
}
