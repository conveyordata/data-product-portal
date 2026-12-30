import { theme } from 'antd';
import { getScoreBracket, ScoreBracket } from '@/utils/governance-score.helper.ts';

export function useScoreColor() {
    const { token } = theme.useToken();
    const colors = {
        [ScoreBracket.Low]: { stroke: token.colorError, text: token.colorError, tag: 'error' },
        [ScoreBracket.Middle]: { stroke: token.volcano6, text: token.colorWarning, tag: 'warning' },
        [ScoreBracket.High]: { stroke: token.colorSuccess, text: token.colorSuccess, tag: 'success' },
    };
    return (score: number) => colors[getScoreBracket(score)];
}
