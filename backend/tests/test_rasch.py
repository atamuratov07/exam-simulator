"""Level 1: Rasch estimation and the score scale, on simulated students."""

import math
import random
from statistics import NormalDist, fmean, pstdev

import pytest

from app.grades.rasch import (
    DROP_PERSON_OUTFIT,
    candidates_line,
    estimate,
    line_for_test,
    probability,
)

ITEMS = 55
STUDENTS = 300


def simulate(seed: int) -> tuple[list[float], list[list[bool]]]:
    rng = random.Random(seed)
    difficulties = [-2 + 4 * i / (ITEMS - 1) for i in range(ITEMS)]
    responses = [
        [rng.random() < probability(theta, d) for d in difficulties]
        for theta in (rng.gauss(0, 1) for _ in range(STUDENTS))
    ]
    return difficulties, responses


def test_difficulties_are_recovered() -> None:
    true, responses = simulate(seed=1)

    found = estimate(responses).difficulties

    assert (
        math.sqrt(fmean((a - b) ** 2 for a, b in zip(found, true, strict=True))) < 0.2
    )


def test_a_wrong_key_and_an_odd_student_stand_out() -> None:
    difficulties, responses = simulate(seed=2)
    swapped = 20
    for row in responses:
        row[swapped] = not row[swapped]
    hardest_half = sorted(range(ITEMS), key=lambda i: difficulties[i])[ITEMS // 2 :]
    responses.append([i in hardest_half for i in range(ITEMS)])

    found = estimate(responses)

    assert found.flagged_items() == [swapped]
    assert found.person_outfit[-1] > DROP_PERSON_OUTFIT


def test_extreme_students_and_items_stay_finite() -> None:
    responses = [
        [True, True, True, True],
        [False, False, False, False],
        [True, True, False, False],
        [True, False, True, False],
        [True, True, True, False],
        [True, False, False, False],
    ]  # everyone between the extremes got the first item right and the last one wrong

    found = estimate(responses)

    assert all(map(math.isfinite, found.difficulties + found.theta_by_score))
    assert found.theta_by_score == sorted(set(found.theta_by_score))
    assert found.difficulties.index(min(found.difficulties)) == 0
    assert found.difficulties.index(max(found.difficulties)) == 3


def test_a_test_is_placed_on_the_candidates_line() -> None:
    mean, spread = 50, 9
    shares = {cut: 1 - NormalDist().cdf((cut - mean) / spread) for cut in (70, 65, 46)}
    thetas = [-1.2, -0.3, 0.4, 0.4, 1.9, 2.6]

    candidates = candidates_line(shares)
    line = line_for_test(candidates, thetas)

    assert candidates == pytest.approx((mean, spread))
    assert line.intercept + line.slope * fmean(thetas) == pytest.approx(mean)
    assert line.slope * pstdev(thetas) == pytest.approx(spread)
