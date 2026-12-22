import { EditOutlined, MenuFoldOutlined, MenuUnfoldOutlined } from '@ant-design/icons';
import { Button, Col, Flex, Row, Tooltip, Typography, theme } from 'antd';
import { type ReactNode, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';

type Props = {
    icon: ReactNode;
    title: string;
    titleExtra?: ReactNode;
    editPath?: string;
    actions?: ReactNode;
    sidebar?: ReactNode;
    children: ReactNode;
};

export function DetailPageLayout({ icon, title, titleExtra, editPath, actions, sidebar, children }: Props) {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
    const { token } = theme.useToken();

    return (
        <Row wrap={false} gutter={token.paddingLG}>
            <Col flex="auto">
                <Flex vertical gap="medium">
                    <Flex justify="space-between" align="center" gap="medium">
                        <Flex gap="medium" align="center">
                            {icon}
                            <Typography.Title level={3} ellipsis={{ tooltip: title, rows: 2 }} style={{ margin: 0 }}>
                                {title}
                            </Typography.Title>
                            {titleExtra}
                        </Flex>
                        <Flex gap="small">
                            {actions}
                            {editPath && (
                                <Button icon={<EditOutlined />} onClick={() => navigate(editPath)}>
                                    {t('Edit')}
                                </Button>
                            )}
                            {sidebar && (
                                <Tooltip title={sidebarCollapsed ? t('Show sidebar') : t('Hide sidebar')}>
                                    <Button
                                        type="text"
                                        icon={sidebarCollapsed ? <MenuFoldOutlined /> : <MenuUnfoldOutlined />}
                                        onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
                                    />
                                </Tooltip>
                            )}
                        </Flex>
                    </Flex>
                    {children}
                </Flex>
            </Col>
            {sidebar && !sidebarCollapsed && (
                <Col flex="280px">
                    <Flex vertical gap="large" align="flex-start">
                        {sidebar}
                    </Flex>
                </Col>
            )}
        </Row>
    );
}
