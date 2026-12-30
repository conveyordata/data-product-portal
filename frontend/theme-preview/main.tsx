import '@/styles/_globals.scss';

import { datamindedThemeConfig as baseTheme } from 'virtual:base-theme';
import { Col, ConfigProvider, Flex, Row, Typography } from 'antd';
import i18n from 'i18next';
import { Fragment, type ReactNode, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { initReactI18next } from 'react-i18next';
import { datamindedThemeConfig } from '@/theme/antd-theme.ts';
import { copyHoverStyles, measureContrast } from './contrast.ts';
import { EXAMPLES } from './examples.tsx';

declare const __THEME_BASE__: string;

const { Paragraph, Text, Title } = Typography;

const THEMES = { [__THEME_BASE__]: baseTheme, 'This checkout': datamindedThemeConfig };

function Example({ children, measure }: { children: ReactNode; measure: boolean }) {
    const ref = useRef<HTMLDivElement>(null);
    const [result, setResult] = useState<ReturnType<typeof measureContrast>>();
    useEffect(() => {
        if (measure && ref.current) setResult(measureContrast(ref.current));
    }, [measure]);

    return (
        <>
            <div ref={ref}>{children}</div>
            {result?.failing.length ? (
                <Text type="danger" style={{ fontSize: 12 }}>
                    Below 4.5: {result.failing.map(({ text, ratio }) => `${text} ${ratio.toFixed(2)}`).join(', ')}
                </Text>
            ) : (
                result &&
                Number.isFinite(result.lowest) && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Contrast {result.lowest.toFixed(2)}
                    </Text>
                )
            )}
        </>
    );
}

function ThemePreview() {
    const [measure, setMeasure] = useState(false);
    useEffect(() => {
        // Form help texts only appear after a moment.
        const timeout = setTimeout(() => {
            copyHoverStyles();
            setMeasure(true);
        }, 500);
        return () => clearTimeout(timeout);
    }, []);

    return (
        <Flex vertical gap="middle" style={{ padding: 32, maxWidth: 1600, margin: '0 auto' }}>
            <Title level={2}>Theme preview</Title>
            <Paragraph>
                Under each example is its lowest text contrast, or the texts below 4.5, the minimum of WCAG AA. Only the
                theme differs between the columns, both use the components of this checkout.
            </Paragraph>
            {Object.entries(EXAMPLES).map(([component, examples]) => (
                <Fragment key={component}>
                    <Row gutter={32}>
                        <Col span={4}>
                            <Title level={4}>{component}</Title>
                        </Col>
                        {Object.keys(THEMES).map((name) => (
                            <Col key={name} span={10}>
                                <Text strong>{name}</Text>
                            </Col>
                        ))}
                    </Row>
                    {Object.entries(examples).map(([name, example]) => (
                        <Row key={name} gutter={32}>
                            <Col span={4}>{name}</Col>
                            {Object.entries(THEMES).map(([themeName, themeConfig]) => (
                                <Col key={themeName} span={10}>
                                    <Example measure={measure}>
                                        {/* Without inherit: false, the theme of the page fills in what this one doesn't set. */}
                                        <ConfigProvider theme={{ ...themeConfig, inherit: false }}>
                                            {example}
                                        </ConfigProvider>
                                    </Example>
                                </Col>
                            ))}
                        </Row>
                    ))}
                </Fragment>
            ))}
        </Flex>
    );
}

i18n.use(initReactI18next).init({ lng: 'en', resources: {}, keySeparator: false, nsSeparator: false });

const root = document.getElementById('root');
if (!root) throw new Error('Root is missing');
createRoot(root).render(
    <ConfigProvider theme={datamindedThemeConfig}>
        <ThemePreview />
    </ConfigProvider>,
);
