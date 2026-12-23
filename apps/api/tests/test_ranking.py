import asyncio

import pytest

from app.ai.gateway import ModelReply
from app.documents.ranking import fuse, rank_by_words, reserve_for_words, words
from evaluation.reranker import rerank


def test_technical_names_match_whole_and_in_parts():
    assert set(words("Set max_age!")) == {"set", "max_age", "max", "age"}


def test_works_for_other_alphabets():
    assert rank_by_words("سياسة الإجازات", ["مواعيد العمل", "سياسة الإجازات السنوية"]) == [1]


def test_rare_words_count_more_than_common_ones():
    texts = ["the port the port the port", "the code E42 means low power", "the port is open"]

    assert rank_by_words("the E42", texts)[0] == 1


def test_word_search_leaves_out_texts_that_share_nothing():
    assert rank_by_words("parking", ["parking zone", "paid leave"]) == [0]
    assert rank_by_words("parking", []) == []


def test_fusion_rewards_agreement():
    assert fuse([1, 2, 3], [2, 4])[0] == 2


@pytest.mark.parametrize(
    ("by_words", "expected"),
    [
        ([9, 8, 7], [0, 1, 9, 8]),  # Two places go to the best word matches.
        ([0, 9], [0, 1, 9, 2]),  # A match that is already chosen doesn't use a place.
        ([], [0, 1, 2, 3]),  # Without word matches, meaning fills every place.
    ],
)
def test_places_reserved_for_words(by_words, expected):
    assert reserve_for_words(list(range(10)), by_words, limit=4, reserved=2)[:4] == expected


@pytest.mark.parametrize(
    ("reply", "expected"), [("3, 1", [2, 0, 1]), ("none", [0, 1, 2]), ("9, 2, 2", [1, 0, 2])]
)
def test_reranking_survives_odd_replies(reply, expected):
    class Gateway:
        async def generate(self, prompt):
            return ModelReply(
                text=reply, model="fake", input_tokens=1, output_tokens=1, truncated=False
            )

    assert asyncio.run(rerank(Gateway(), "question", ["a", "b", "c"])) == expected
