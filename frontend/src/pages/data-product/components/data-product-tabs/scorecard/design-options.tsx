import { BgColorsOutlined } from '@ant-design/icons';
import { Flex, FloatButton, Popover, Segmented, Typography } from 'antd';
import { useSyncExternalStore } from 'react';

export enum ScoreIndicatorOption {
    CircleNumber = 'circle-number',
    CircleEmpty = 'circle-empty',
    Gauge = 'gauge',
}

export enum CompactScoreOption {
    Dot = 'dot',
    Tag = 'tag',
    Text = 'text',
    Bar = 'bar',
}

export enum AreaLayoutOption {
    Grid = 'grid',
    Stacked = 'stacked',
    Table = 'table',
}

export enum OrangeOption {
    Orange = 'orange',
    Gold = 'gold',
    Volcano = 'volcano',
}

type DesignOptions = {
    indicator: ScoreIndicatorOption;
    compact: CompactScoreOption;
    layout: AreaLayoutOption;
    orange: OrangeOption;
};

const STORAGE_KEY = 'governance-design-options';
const DEFAULTS: DesignOptions = {
    indicator: ScoreIndicatorOption.CircleNumber,
    compact: CompactScoreOption.Tag,
    layout: AreaLayoutOption.Grid,
    orange: OrangeOption.Orange,
};
const listeners = new Set<() => void>();

function read(): DesignOptions {
    try {
        const stored = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') };
        const valid = (value: string, values: object) => Object.values(values).includes(value);
        return {
            indicator: valid(stored.indicator, ScoreIndicatorOption) ? stored.indicator : DEFAULTS.indicator,
            compact: valid(stored.compact, CompactScoreOption) ? stored.compact : DEFAULTS.compact,
            layout: valid(stored.layout, AreaLayoutOption) ? stored.layout : DEFAULTS.layout,
            orange: valid(stored.orange, OrangeOption) ? stored.orange : DEFAULTS.orange,
        };
    } catch {
        return DEFAULTS;
    }
}

let current = read();

function update(change: Partial<DesignOptions>) {
    current = { ...current, ...change };
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(current));
    } catch {
        // storage unavailable: keep the choice for this session only
    }
    for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
}

export function useDesignOptions() {
    return useSyncExternalStore(subscribe, () => current);
}

export function DesignOptionsPanel() {
    const options = useDesignOptions();
    const content = (
        <Flex vertical gap="middle">
            <Flex vertical gap="small">
                <Typography.Text strong>Large score (top right, score tab)</Typography.Text>
                <Segmented
                    value={options.indicator}
                    onChange={(indicator) => update({ indicator })}
                    options={[
                        { label: 'Circle + number', value: ScoreIndicatorOption.CircleNumber },
                        { label: 'Circle', value: ScoreIndicatorOption.CircleEmpty },
                        { label: 'Gauge', value: ScoreIndicatorOption.Gauge },
                    ]}
                />
            </Flex>
            <Flex vertical gap="small">
                <Typography.Text strong>Compact score (areas, marketplace, studio)</Typography.Text>
                <Segmented
                    value={options.compact}
                    onChange={(compact) => update({ compact })}
                    options={[
                        { label: 'Tag', value: CompactScoreOption.Tag },
                        { label: 'Dot', value: CompactScoreOption.Dot },
                        { label: 'Number', value: CompactScoreOption.Text },
                        { label: 'Bar', value: CompactScoreOption.Bar },
                    ]}
                />
            </Flex>
            <Flex vertical gap="small">
                <Typography.Text strong>Area layout</Typography.Text>
                <Segmented
                    value={options.layout}
                    onChange={(layout) => update({ layout })}
                    options={[
                        { label: '2 × 2 cards', value: AreaLayoutOption.Grid },
                        { label: 'Stacked', value: AreaLayoutOption.Stacked },
                        { label: 'One table', value: AreaLayoutOption.Table },
                    ]}
                />
            </Flex>
            <Flex vertical gap="small">
                <Typography.Text strong>Middle colour (33–66%)</Typography.Text>
                <Segmented
                    value={options.orange}
                    onChange={(orange) => update({ orange })}
                    options={[
                        { label: 'Orange', value: OrangeOption.Orange },
                        { label: 'Gold', value: OrangeOption.Gold },
                        { label: 'Volcano', value: OrangeOption.Volcano },
                    ]}
                />
            </Flex>
        </Flex>
    );
    return (
        <Popover content={content} title="Governance design options" trigger="click" placement="leftBottom">
            <FloatButton icon={<BgColorsOutlined />} tooltip="Governance design options" />
        </Popover>
    );
}
