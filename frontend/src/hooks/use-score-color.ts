import { theme } from 'antd';
import { getScoreBracket, ScoreBracket } from '@/utils/governance-score.helper.ts';

export function useScoreColor() {
    const { token } = theme.useToken();
    const colors = {
        [ScoreBracket.Low]: { stroke: token.colorError, tag: 'error' },
        [ScoreBracket.Middle]: { stroke: token.orange6, tag: 'orange' },
        [ScoreBracket.High]: { stroke: token.colorSuccess, tag: 'success' },
    };
    return (score: number) => colors[getScoreBracket(score)];
}
