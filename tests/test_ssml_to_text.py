import pytest

from ssml_to_text import convert


def test_digits_are_read_one_by_one():
    result = convert('<speak>Order <say-as interpret-as="digits">4321</say-as>.</speak>')
    assert result.text == "Order 4-3-2-1."
    assert result.flags == []


def test_characters_are_spelled_in_capitals():
    result = convert('<speak>Code <say-as interpret-as="characters">k7q2</say-as>.</speak>')
    assert result.text == "Code K-7-Q-2."


@pytest.mark.parametrize("kind, value", [
    ("telephone", "(415) 555-2876"),
    ("currency", "$12.13"),
    ("date", "10/24/2026"),
])
def test_entities_the_server_normalizes_are_left_as_written(kind, value):
    result = convert(f'<speak>It is <say-as interpret-as="{kind}">{value}</say-as>.</speak>')
    assert result.text == f"It is {value}."


def test_short_break_becomes_a_comma_and_long_break_an_ellipsis():
    assert convert('So<break time="300ms"/>here we go').text == "So, here we go"
    assert convert('So<break time="1.5s"/>here we go').text == "So... here we go"
    assert convert('So<break strength="x-strong"/>here we go').text == "So... here we go"


def test_break_after_punctuation_adds_nothing():
    assert convert('Done.<break time="2s"/>Next.').text == "Done. Next."


def test_emphasis_is_capitalized_and_sub_uses_the_alias():
    result = convert('<speak>You call <emphasis>that</emphasis> a <sub alias="World Wide '
                     'Web Consortium">W3C</sub> spoon?</speak>')
    assert result.text == "You call THAT a World Wide Web Consortium spoon?"


def test_paragraphs_end_sentences():
    result = convert("<speak><p>Thanks for calling</p><p>How can I help?</p></speak>")
    assert result.text == "Thanks for calling. How can I help?"


def test_tags_without_an_equivalent_keep_their_text_and_are_flagged():
    result = convert('<speak><prosody rate="slow">Please hold.</prosody> '
                     '<phoneme alphabet="ipa" ph="pɪˈkɑːn">Pecan</phoneme> pie. '
                     '<amazon:effect name="whispered">Quietly.</amazon:effect></speak>')
    assert result.text == "Please hold. Pecan pie. Quietly."
    assert len(result.flags) == 3
    assert any("prosody" in f for f in result.flags)
    assert any("phoneme" in f for f in result.flags)
    assert any("amazon:effect" in f for f in result.flags)


def test_square_bracket_tags_are_removed_because_they_are_read_aloud():
    result = convert("<speak>One moment [pause] please. &amp; thanks</speak>")
    assert result.text == "One moment please. & thanks"
    assert result.flags == ["[pause]: square-bracket tags are read aloud; removed"]
