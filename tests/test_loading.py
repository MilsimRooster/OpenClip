from openclip.loading import LOADING_MESSAGES, loading_message_at


def test_loading_message_at_wraps_through_messages():
    assert loading_message_at(0) == LOADING_MESSAGES[0]
    assert loading_message_at(len(LOADING_MESSAGES)) == LOADING_MESSAGES[0]


def test_loading_messages_include_discombobulator_bit():
    assert any("discombobulator" in message.lower() for message in LOADING_MESSAGES)
