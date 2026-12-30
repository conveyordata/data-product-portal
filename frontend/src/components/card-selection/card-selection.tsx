import { Card, Flex, Tooltip, theme } from 'antd';
import type * as React from 'react';
import { cloneElement } from 'react';
import styles from './card-selection.module.scss';

type CardSelectionOption<T> = {
    title: string;
    description?: string;
    icon?: React.JSX.Element;
    value: T;
    dataCy?: string;
    disabledReason?: string;
};

type Props<T> = {
    value?: T;
    onChange?: (t: T) => void;
    options: CardSelectionOption<T>[];
    style?: React.CSSProperties;
};

export const CardSelection = <T,>({ options, onChange, value, style }: Props<T>) => {
    const { token } = theme.useToken();
    return (
        <Flex gap="medium" wrap style={style}>
            {options.map((option) => (
                <Tooltip key={option.value as string} title={option.disabledReason}>
                    <Card
                        style={{
                            flex: 1,
                            ...(option.disabledReason && {
                                backgroundColor: token.colorBgContainerDisabled,
                                cursor: 'not-allowed',
                            }),
                        }}
                        hoverable={!option.disabledReason}
                        aria-disabled={!!option.disabledReason}
                        onClick={option.disabledReason ? undefined : () => onChange?.(option.value)}
                        className={value === option.value ? styles.selectedCard : ''}
                    >
                        <Card.Meta
                            avatar={
                                option.icon
                                    ? cloneElement(option.icon, {
                                          className: [
                                              option.icon.props.className,
                                              value === option.value
                                                  ? styles.selectedCardIcon
                                                  : styles.selectableCardIcon,
                                          ]
                                              .filter(Boolean)
                                              .join(' '),
                                      })
                                    : undefined
                            }
                            title={option.title}
                            description={option.description}
                        />
                    </Card>
                </Tooltip>
            ))}
        </Flex>
    );
};
