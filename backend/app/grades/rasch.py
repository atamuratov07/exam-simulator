import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist, correlation, fmean, linear_regression, pstdev
from typing import NamedTuple

# Winsteps' extreme score adjustment: an item that everyone or nobody got right, and the
# raw scores of none and all, get finite measures.
EXTREME = 0.3
TOLERANCE = 1e-6
MAX_ITERATIONS = 500
MAX_STEP = 1.0  # logits per Newton step, so a poor start can't overshoot
FLAG_ITEM_OUTFIT = 1.5
DROP_PERSON_OUTFIT = 2.0


@dataclass(frozen=True)
class Estimate:
    difficulties: list[float]
    theta_by_score: list[float]
    item_outfit: list[float]
    item_correlation: list[float | None]
    person_outfit: list[float]

    def flagged_items(self) -> list[int]:
        return [
            i
            for i, (outfit, r) in enumerate(
                zip(self.item_outfit, self.item_correlation, strict=True)
            )
            if outfit > FLAG_ITEM_OUTFIT or (r is not None and r < 0)
        ]


class Line(NamedTuple):
    intercept: float
    slope: float


def estimate(responses: Sequence[Sequence[bool]]) -> Estimate:
    length = len(responses[0])
    scores = [sum(row) for row in responses]
    middle = [n for n, score in enumerate(scores) if 0 < score < length]
    if not middle:
        raise ValueError("Estimation needs a raw score between none and all")

    groups = Counter(scores[n] for n in middle)
    totals = [
        min(max(sum(responses[n][i] for n in middle), EXTREME), len(middle) - EXTREME)
        for i in range(length)
    ]
    # JMLE spreads difficulties too far by L / (L - 1); this is Wright's correction.
    difficulties = [d * (length - 1) / length for d in jmle(groups, totals)]
    theta_by_score = [
        person_measure(difficulties, min(max(score, EXTREME), length - EXTREME))
        for score in range(length + 1)
    ]

    thetas = [theta_by_score[score] for score in scores]
    squared_residuals = [
        [residual(x, theta, d) for x, d in zip(row, difficulties, strict=True)]
        for row, theta in zip(responses, thetas, strict=True)
    ]
    return Estimate(
        difficulties=difficulties,
        theta_by_score=theta_by_score,
        item_outfit=[
            fmean(squared_residuals[n][i] for n in middle) for i in range(length)
        ],
        item_correlation=[
            point_measure(
                [responses[n][i] for n in middle], [thetas[n] for n in middle]
            )
            for i in range(length)
        ],
        person_outfit=[fmean(row) for row in squared_residuals],
    )


def jmle(groups: Mapping[int, int], totals: Sequence[float]) -> list[float]:
    people = sum(groups.values())
    difficulties = centered([math.log((people - t) / t) for t in totals])
    for _ in range(MAX_ITERATIONS):
        thetas = {score: person_measure(difficulties, score) for score in groups}
        steps: list[float] = []
        for difficulty, total in zip(difficulties, totals, strict=True):
            chances = [
                (n, probability(thetas[s], difficulty)) for s, n in groups.items()
            ]
            expected = sum(n * p for n, p in chances)
            information = sum(n * p * (1 - p) for n, p in chances)
            steps.append(clip((expected - total) / information))
        difficulties = centered(
            [d + s for d, s in zip(difficulties, steps, strict=True)]
        )
        if max(map(abs, steps)) < TOLERANCE:
            break
    return difficulties


def person_measure(difficulties: Sequence[float], score: float) -> float:
    theta = math.log(score / (len(difficulties) - score))
    for _ in range(MAX_ITERATIONS):
        chances = [probability(theta, d) for d in difficulties]
        step = clip((score - sum(chances)) / sum(p * (1 - p) for p in chances))
        theta += step
        if abs(step) < TOLERANCE:
            break
    return theta


def probability(theta: float, difficulty: float) -> float:
    # Written in two halves so math.exp never overflows.
    distance = theta - difficulty
    if distance >= 0:
        return 1 / (1 + math.exp(-distance))
    odds = math.exp(distance)
    return odds / (1 + odds)


def residual(correct: bool, theta: float, difficulty: float) -> float:
    p = probability(theta, difficulty)
    return (correct - p) ** 2 / (p * (1 - p))


def point_measure(answers: Sequence[bool], thetas: Sequence[float]) -> float | None:
    if len(set(answers)) < 2 or len(set(thetas)) < 2:
        return None
    return correlation(answers, thetas)


def candidates_line(share_at_least: Mapping[int, float]) -> Line:
    # Each cut's place on a bell curve of all candidates, in standard deviations.
    places = [NormalDist().inv_cdf(1 - share) for share in share_at_least.values()]
    slope, intercept = linear_regression(places, [float(c) for c in share_at_least])
    return Line(intercept, slope)


def line_for_test(candidates: Line, thetas: Sequence[float]) -> Line:
    slope = candidates.slope / pstdev(thetas)
    return Line(candidates.intercept - slope * fmean(thetas), slope)


def centered(values: Sequence[float]) -> list[float]:
    mean = fmean(values)
    return [v - mean for v in values]


def clip(step: float) -> float:
    return max(-MAX_STEP, min(MAX_STEP, step))
