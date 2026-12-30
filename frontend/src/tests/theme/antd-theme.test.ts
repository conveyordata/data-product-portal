import { FastColor } from '@ant-design/fast-color';
import { theme } from 'antd';
import { describe, expect, it } from 'vitest';
import { datamindedThemeConfig } from '@/theme/antd-theme.ts';

const designToken = () => theme.getDesignToken(datamindedThemeConfig);

const contrast = (text: string, background: string) => {
    const backgroundLuminance = new FastColor(background).getLuminance();
    const textLuminance = new FastColor(text).onBackground(background).getLuminance();
    const [dark, light] = [backgroundLuminance, textLuminance].sort((a, b) => a - b);
    return (light + 0.05) / (dark + 0.05);
};

describe('datamindedThemeConfig', () => {
    it('uses the harmonised green as the success colour', () => {
        const token = designToken();

        expect(token.colorSuccess.toLowerCase()).toBe('#03753e');
        expect(token.colorSuccessBg.toLowerCase()).toBe('#e5faea');
        expect(token.colorSuccessBorder.toLowerCase()).toBe('#b6e7c4');
    });

    it('sets the light preset green shades in the algorithm, because antd overwrites their CSS variables when they are in token', () => {
        const { algorithm } = datamindedThemeConfig;
        if (typeof algorithm !== 'function') throw new Error('Expected a single theme algorithm');

        const mapToken = algorithm(theme.defaultSeed);

        expect([mapToken.green1, mapToken.green2, mapToken.green3]).toEqual(['#E5FAEA', '#CFF2D9', '#B6E7C4']);
    });

    it.each([
        'colorPrimary',
        'colorSuccess',
        'colorWarning',
        'colorError',
        'colorInfo',
        'colorPrimaryHover',
        'colorSuccessHover',
        'colorErrorHover',
        'colorLinkHover',
        'colorTextDescription',
        'colorTextPlaceholder',
    ] as const)('keeps %s readable on white', (name) => {
        expect(contrast(designToken()[name], '#FFFFFF')).toBeGreaterThanOrEqual(4.5);
    });

    it.each([
        ['colorPrimary', 'colorPrimaryBg'],
        ['colorSuccess', 'colorSuccessBg'],
        ['colorWarning', 'colorWarningBg'],
        ['colorError', 'colorErrorBg'],
        ['colorInfo', 'colorInfoBg'],
    ] as const)('keeps %s readable on %s', (text, background) => {
        const token = designToken();
        expect(contrast(token[text], token[background])).toBeGreaterThanOrEqual(4.5);
    });

    // Warnings in a table have a coloured icon with black text, and icons need less contrast than text.
    it.each([
        ['colorSuccess', 4.5],
        ['colorError', 4.5],
        ['colorInfo', 4.5],
        ['colorLinkHover', 4.5],
        ['colorTextDescription', 4.5],
        ['colorWarning', 3],
    ] as const)('keeps %s readable on a hovered table row', (name, minimum) => {
        const rowHoverBg = datamindedThemeConfig.components?.Table?.rowHoverBg;
        if (!rowHoverBg) throw new Error('Expected a background for hovered table rows');
        expect(contrast(designToken()[name], rowHoverBg)).toBeGreaterThanOrEqual(minimum);
    });
});
