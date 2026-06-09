from openclip.layout import grid_position


def test_grid_position_places_cards_in_two_columns():
    assert grid_position(0, columns=2) == (0, 0)
    assert grid_position(1, columns=2) == (0, 1)
    assert grid_position(2, columns=2) == (1, 0)
    assert grid_position(3, columns=2) == (1, 1)
