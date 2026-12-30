import { FastColor } from '@ant-design/fast-color';
import { type ThemeConfig, theme } from 'antd';

const antdDefaults = theme.getDesignToken();

const colorPrimary = '#543EDC';
const primaryTint = (alpha: number) =>
    new FastColor(colorPrimary).setA(alpha).onBackground(antdDefaults.colorBgContainer).toHexString();

// Our dark blue, for the sidebar and the menu in it
const sidebarBg = '#080635';

const colorSuccess = '#03753E';
// colorSuccess's hue in OKLCH, with lightness 0.965, 0.93, 0.885 and chroma 0.03, 0.05, 0.07. Regenerate them if it
// changes.
const lightGreens = { green1: '#E5FAEA', green2: '#CFF2D9', green3: '#B6E7C4' };

const colorTextDescription = 'rgba(0, 0, 0, 0.55)';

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

// Every colour in this file needs a reason, otherwise leave it to antd. "Readable" means a contrast of 4.5:1 (WCAG AA).
const datamindedThemeConfig: ThemeConfig = {
    // Backgrounds of <Button color="green" variant="filled">: normal, hovered and pressed. The ones antd derives are too
    // dark for the green text.
    // The first is also the background of <Tag color="green">, such as the tag of a green lifecycle.
    // They only work here: when set in `token`, antd still uses its derived shades in the CSS.
    algorithm: (seedToken) => ({ ...theme.defaultAlgorithm(seedToken), ...lightGreens }),
    components: {
        // antd's header is dark and its page is grey, ours are white
        Layout: {
            siderBg: sidebarBg,
            bodyBg: '#FFF',
            headerBg: antdDefaults.colorBgContainer,
        },
        Button: {
            borderRadius: 10,
            primaryShadow: 'none',
            dangerShadow: 'none', // Remove shadow from danger buttons to align with design
        },
        Menu: {
            darkItemBg: sidebarBg,
            itemBorderRadius: 10,
            subMenuItemBorderRadius: 10,
            itemMarginInline: 5,
        },
        Table: {
            // Tints of the primary colour. antd's grey for a hovered row is barely visible, and the sorted column gets a
            // lighter tint of the same colour. On a darker row, grey text is not readable. Orange text is not readable on
            // this one either, so warnings in a table have an orange icon and black text.
            rowHoverBg: primaryTint(0.12),
            bodySortBg: primaryTint(0.04),
            headerSortActiveBg: primaryTint(0.1),
        },
        Input: {
            activeShadow: 'none',
        },
        Descriptions: {
            labelColor: colorTextDescription, // antd uses colorTextTertiary here, which is not readable
        },
    },
    token: {
        fontFamily: 'DM Sans, sans-serif',
        // Main colours: readable as text on white, and with white text on them. The hovers, backgrounds
        // and borders below do not follow when you change one, so check those too.
        colorPrimary,
        colorInfo: '#5B21B6', // Also used for links
        colorSuccess,
        green: colorSuccess, // For <Button color="green"> and <Tag color="green">
        colorWarning: '#D04000', // A darker orange looks brown
        colorError: '#C4232B',
        // Hover: antd lightens the main colour, which makes it unreadable, so these are darker instead.
        colorPrimaryHover: '#4634C9',
        colorLinkHover: '#4A1899',
        colorSuccessHover: '#026237', // Only for the green quick action on the home page
        colorErrorHover: '#A81B23',
        // Backgrounds of tags and alerts: on the ones antd derives from our success and warning, tag text in the main
        // colour is not readable. The one it derives from our error is fine. Info is only a softer purple.
        colorInfoBg: '#F5F3FF',
        colorSuccessBg: lightGreens.green1,
        colorWarningBg: '#FFFAF2',
        // Background of a pressed text button with `danger`: the one antd derives from our error is too dark for the text,
        // so this is the default one of antd.
        colorErrorBgActive: antdDefaults.colorErrorBgActive,
        // Borders of alerts and outlined tags: a design choice, soft to match the backgrounds. The ones antd
        // derives are darker.
        colorInfoBorder: '#DDD6FE',
        colorSuccessBorder: lightGreens.green3,
        colorWarningBorder: '#FFD591',
        colorErrorBorder: antdDefaults.colorErrorBorder, // The navbar also uses it, as background of the user avatar
        // Text: antd's description and placeholder greys are not readable. This is the lightest one that is, also on
        // light grey.
        colorTextDescription,
        colorTextPlaceholder: colorTextDescription,
        ...spacingTokens,
    },
};

export { datamindedThemeConfig };
