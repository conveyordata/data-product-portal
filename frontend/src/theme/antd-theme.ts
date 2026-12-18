import { FastColor } from '@ant-design/fast-color';
import { type ThemeConfig, theme } from 'antd';

const { getDesignToken } = theme;

const token = getDesignToken();

const siderBg = '#E01E1E';
const colorPrimary = '#543EDC';
const primaryTint = (alpha: number) =>
    new FastColor(colorPrimary).setA(alpha).onBackground(token.colorBgContainer).toHexString();

// antd's green (#52C41A) shifted in OKLCH towards colorPrimary's hue and lightness: white text on it goes from 2.3:1
// to 5.8:1 (WCAG AA). From a seed this dark antd's light shades turn grey (green1 #A3B5A9), so lightGreens are OKLCH
// tints of colorSuccess (regenerate them if it changes), used for the success bg/border and as green1-3 (Button
// color="green" variant="filled": bg, hover, active). A rendered Button ignores green1-3 in `token`, hence `algorithm`.
const colorSuccess = '#03753E';
const lightGreens = { green1: '#E5FAEA', green2: '#CFF2D9', green3: '#B6E7C4' };

const spacingTokens = {
    marginSM: 16,
    margin: 24,
    marginMD: 24,
    marginLG: 32,
    paddingSM: 16,
    padding: 24,
    paddingMD: 24,
    paddingLG: 32,
};

const datamindedThemeConfig: ThemeConfig = {
    algorithm: (seedToken) => ({ ...theme.defaultAlgorithm(seedToken), ...lightGreens }),
    components: {
        Layout: {
            siderBg,
            bodyBg: '#FFF',
            headerBg: token.colorBgContainer,
        },
        Button: {
            borderRadius: 10,
            primaryShadow: 'none',
            dangerShadow: 'none', // Remove shadow from danger buttons to align with design
        },
        Menu: {
            darkItemBg: siderBg,
            itemBorderRadius: 10,
            darkPopupBg: siderBg,
            subMenuItemBorderRadius: 10,
            itemMarginInline: 5,
        },
        Select: {
            optionSelectedBg: 'transparent',
        },
        Table: {
            rowHoverBg: primaryTint(0.14),
            bodySortBg: primaryTint(0.04),
            headerSortActiveBg: primaryTint(0.1),
        },
        Input: {
            activeShadow: 'none',
        },
        Badge: {
            colorInfo: '#E6B14B',
        },
    },
    token: {
        fontFamily: 'DM Sans, sans-serif',
        // -------- Brand Colors ---------
        // Primary
        colorPrimary,
        // Info
        colorInfo: '#5B21B6',
        colorInfoBg: '#F5F3FF',
        colorInfoBorder: '#DDD6FE',
        colorInfoTextHover: token.colorPrimaryTextHover,
        // Success
        colorSuccess,
        green: colorSuccess,
        colorSuccessBg: lightGreens.green1,
        colorSuccessBorder: lightGreens.green3,
        ...spacingTokens,
    },
};

export { datamindedThemeConfig };
