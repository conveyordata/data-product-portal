export enum ScoreBracket {
    Low = 'low',
    Middle = 'middle',
    High = 'high',
}

export function getScoreBracket(score: number) {
    if (score < 33) return ScoreBracket.Low;
    if (score < 66) return ScoreBracket.Middle;
    return ScoreBracket.High;
}
