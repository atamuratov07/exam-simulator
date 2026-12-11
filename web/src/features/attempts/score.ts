import type { SubmittedAttempt } from './useAttempts'

type Method = SubmittedAttempt['test']['scoring']['method']

const SCORE: Record<Method, (attempt: SubmittedAttempt) => string> = {
	per_item: attempt => `${attempt.score}/${attempt.max_score}`,
}

export function scoreText(attempt: SubmittedAttempt): string {
	return SCORE[attempt.test.scoring.method](attempt)
}
