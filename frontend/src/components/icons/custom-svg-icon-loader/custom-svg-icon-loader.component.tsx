import Icon from '@ant-design/icons';
import type { CustomIconComponentProps } from '@ant-design/icons/lib/components/Icon';
import clsx from 'clsx';
import type { ComponentType, ForwardRefExoticComponent, SVGProps } from 'react';

import styles from './custom-svg-icon-loader.module.scss';

type Props = {
    iconComponent:
        | ComponentType<CustomIconComponentProps | SVGProps<SVGSVGElement>>
        | ForwardRefExoticComponent<CustomIconComponentProps>
        | undefined;
    //'font-small' matches the size of small fonts, used for inline icons, also matches the size of the default antd icon size
    size?: 'font-small' | 'x-small' | 'small' | 'default' | 'large' | 'x-large';
    color?: 'primary' | 'success' | 'warning' | 'danger' | 'info' | 'light' | 'dark';
    className?: string;
};
export const CustomSvgIconLoader = ({
    iconComponent,
    size = 'default',
    color = 'primary',
    className,
    ...otherProps
}: Props) => {
    return (
        <Icon
            component={iconComponent}
            className={clsx(
                [styles.defaultIcon, styles[size]],
                {
                    [styles[color]]: color,
                },
                className,
            )}
            {...otherProps}
        />
    );
};
