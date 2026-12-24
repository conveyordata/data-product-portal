import { Card, Flex, Typography, theme } from 'antd';
import type * as React from 'react';
import { cloneElement } from 'react';
import styles from './card-selection.module.scss';

type CardSelectionOption<T> = {
    title: string;
    description?: string;
    icon?: React.JSX.Element;
    value: T;
    dataCy?: string;
    disabled?: boolean;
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
                <Card
                    key={option.value as string}
                    style={{
                        flex: '1 1 0',
                        minWidth: token.screenXS / 2,
                        ...(option.disabled && {
                            backgroundColor: token.colorBgContainerDisabled,
                            cursor: 'not-allowed',
                        }),
                    }}
                    styles={{ body: { height: '100%' } }}
                    hoverable={!option.disabled}
                    aria-disabled={option.disabled}
                    onClick={option.disabled ? undefined : () => onChange?.(option.value)}
                    className={value === option.value ? styles.selectedCard : ''}
                >
                    <Card.Meta
                        styles={{ root: { alignItems: 'center', height: '100%' }, title: { whiteSpace: 'normal' } }}
                        avatar={
                            option.icon
                                ? cloneElement(option.icon, {
                                      className: [
                                          option.icon.props.className,
                                          value === option.value ? styles.selectedCardIcon : styles.selectableCardIcon,
                                      ]
                                          .filter(Boolean)
                                          .join(' '),
                                  })
                                : undefined
                        }
                        title={
                            option.disabled ? <Typography.Text disabled>{option.title}</Typography.Text> : option.title
                        }
                        description={option.description}
                    />
                </Card>
            ))}
        </Flex>
    );
};
