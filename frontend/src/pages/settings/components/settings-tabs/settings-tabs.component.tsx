import Icon, {
    InfoCircleOutlined,
    RobotOutlined,
    SafetyOutlined,
    SettingOutlined,
    TeamOutlined,
} from '@ant-design/icons';
import { Tabs } from 'antd';
import { type ReactNode, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import chipIcon from '@/assets/icons/data-product-types/chip-icon.svg?react';
import { DataProductOutlined, OutputPortOutlined } from '@/components/icons';
import { useTabParam } from '@/hooks/use-tab-param.tsx';
import { DataProductSettingScope } from '@/store/api/services/generated/configurationDataProductSettingsApi.ts';
import { AccessPolicyTab } from './access-policy-tab/access-policy-tab.component';
import { DataProductSettingsTable } from './components/data-product-settings-table/data-product-settings-table.component';
import { DataProductTab } from './data-product-tab/data-product-tab.component';
import { GeneralTab } from './general-tab/general-tab.component';
import { MetadataTab } from './metadata-tab/metadata-tab.component';
import { PlatformTab } from './platform-tab/platform-tab.component';
import { PortalAiTab } from './portal-ai-tab/portal-ai-tab.component';
import { RolesTab } from './roles-tab/roles-tab.component';

enum TabKeys {
    General = 'general',
    DataProduct = 'data-product',
    OutputPort = 'output-port',
    Platform = 'platform',
    Roles = 'roles',
    Metadata = 'metadata',
    AccessPolicy = 'access-policy',
    PortalAi = 'portal-ai',
}

type Tab = {
    label: string;
    key: TabKeys;
    icon?: ReactNode;
    children: ReactNode;
    hidden?: boolean;
};

export function SettingsTabs() {
    const { t } = useTranslation();
    const { activeTab, onTabChange } = useTabParam(TabKeys.General, Object.values(TabKeys));

    const tabs: Tab[] = useMemo(() => {
        return [
            {
                label: t('General'),
                key: TabKeys.General,
                children: <GeneralTab />,
                icon: <SettingOutlined />,
            },
            {
                label: t('Data Product'),
                key: TabKeys.DataProduct,
                children: <DataProductTab />,
                icon: <DataProductOutlined />,
            },
            {
                label: t('Output Port'),
                key: TabKeys.OutputPort,
                children: <DataProductSettingsTable scope={DataProductSettingScope.Dataset} />,
                icon: <OutputPortOutlined />,
            },
            {
                label: t('Metadata'),
                key: TabKeys.Metadata,
                children: <MetadataTab />,
                icon: <InfoCircleOutlined />,
            },
            {
                label: t('Platform'),
                key: TabKeys.Platform,
                children: <PlatformTab />,
                icon: <Icon component={chipIcon} />,
                hidden: true,
            },
            {
                label: t('Roles'),
                key: TabKeys.Roles,
                children: <RolesTab />,
                icon: <TeamOutlined />,
            },
            {
                label: t('Access Policy'),
                key: TabKeys.AccessPolicy,
                children: <AccessPolicyTab />,
                icon: <SafetyOutlined />,
            },
            {
                label: t('Portal AI'),
                key: TabKeys.PortalAi,
                children: <PortalAiTab />,
                icon: <RobotOutlined />,
            },
        ];
    }, [t]);

    return (
        <Tabs
            activeKey={activeTab}
            onChange={onTabChange}
            items={tabs
                .filter((tab) => !tab.hidden)
                .map(({ key, label, icon, children }) => {
                    return {
                        label,
                        key,
                        children,
                        icon,
                    };
                })}
            size="middle"
        />
    );
}
