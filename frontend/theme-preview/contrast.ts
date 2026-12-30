import { FastColor } from '@ant-design/fast-color';

const MINIMUM = 4.5;

function backgroundOf(element: Element | null): FastColor {
    if (!element) return new FastColor('#fff');
    return new FastColor(getComputedStyle(element).backgroundColor).onBackground(backgroundOf(element.parentElement));
}

function opacityOf(element: Element | null): number {
    return element ? Number(getComputedStyle(element).opacity) * opacityOf(element.parentElement) : 1;
}

function contrast(element: Element, color: string) {
    const background = backgroundOf(element);
    const parsed = new FastColor(color);
    const text = parsed.setA(parsed.a * opacityOf(element)).onBackground(background);
    const [dark, light] = [text.getLuminance(), background.getLuminance()].sort((a, b) => a - b);
    return (light + 0.05) / (dark + 0.05);
}

// WCAG has no minimum for disabled controls.
const isIgnored = (element: Element) =>
    element.closest('[disabled], [aria-disabled="true"], [aria-hidden="true"], .ant-typography-disabled');

export function measureContrast(root: Element) {
    const texts: { text: string; ratio: number }[] = [];
    const add = (element: Element, text: string, color: string) => {
        if (text && !isIgnored(element)) texts.push({ text, ratio: contrast(element, color) });
    };
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
        const element = walker.currentNode.parentElement;
        if (element) add(element, walker.currentNode.textContent?.trim() ?? '', getComputedStyle(element).color);
    }
    for (const input of root.querySelectorAll('input')) {
        if (input.value) add(input, input.value, getComputedStyle(input).color);
        else add(input, input.placeholder, getComputedStyle(input, '::placeholder').color);
    }
    return {
        lowest: Math.min(...texts.map(({ ratio }) => ratio)),
        failing: texts.filter(({ ratio }) => ratio < MINIMUM),
    };
}

// Copies every :hover rule to a class, so the page can show hovered components without a mouse.
export const HOVERED = 'is-hovered';

export function copyHoverStyles() {
    const rules = [...document.styleSheets].flatMap((sheet) => [...sheet.cssRules]);
    const style = document.createElement('style');
    style.textContent = rules
        .map((rule) => rule.cssText)
        .filter((css) => css.includes(':hover'))
        .map((css) => css.replace(/:hover/g, `.${HOVERED}`))
        .join('\n');
    document.head.append(style);
}
