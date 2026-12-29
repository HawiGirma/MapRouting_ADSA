"""Unit tests for the Haversine heuristic in algorithms.heuristics."""

import math

import pytest

from algorithms.heuristics import (
    EARTH_RADIUS_METERS,
    haversine_distance,
    make_goal_heuristic,
)

# One degree of latitude along a meridian is exactly R * (pi / 180) meters.
ONE_DEGREE_METERS = EARTH_RADIUS_METERS * math.pi / 180.0


def coords(node, lat, lng):
    return {node: {"lat": lat, "lng": lng}}


def test_identical_nodes_return_zero():
    coordinates = coords(1, 8.90, 38.80)
    assert haversine_distance(1, 1, coordinates) == 0.0


def test_identical_coordinates_return_zero():
    coordinates = {1: {"lat": 8.90, "lng": 38.80}, 2: {"lat": 8.90, "lng": 38.80}}
    assert haversine_distance(1, 2, coordinates) == pytest.approx(0.0, abs=1e-9)


def test_latitude_delta_uses_meridian_distance():
    coordinates = {
        1: {"lat": 8.90, "lng": 38.80},
        2: {"lat": 8.91, "lng": 38.80},
    }
    assert haversine_distance(1, 2, coordinates) == pytest.approx(
        0.01 * ONE_DEGREE_METERS, rel=1e-6
    )


def test_longitude_delta_at_equator():
    coordinates = {
        1: {"lat": 0.0, "lng": 10.0},
        2: {"lat": 0.0, "lng": 10.01},
    }
    assert haversine_distance(1, 2, coordinates) == pytest.approx(
        0.01 * ONE_DEGREE_METERS, rel=1e-6
    )


def test_longitude_delta_scales_with_cosine_of_latitude():
    latitude = 8.888
    coordinates = {
        1: {"lat": latitude, "lng": 38.80},
        2: {"lat": latitude, "lng": 38.81},
    }
    expected = 0.01 * ONE_DEGREE_METERS * math.cos(math.radians(latitude))
    assert haversine_distance(1, 2, coordinates) == pytest.approx(expected, rel=1e-6)


def test_result_is_non_negative_and_finite():
    coordinates = {
        1: {"lat": 8.85, "lng": 38.77},
        2: {"lat": 8.92, "lng": 38.84},
    }
    distance = haversine_distance(1, 2, coordinates)
    assert distance >= 0.0
    assert math.isfinite(distance)


def test_result_is_expressed_in_meters():
    coordinates = {
        1: {"lat": 8.90, "lng": 38.80},
        2: {"lat": 9.00, "lng": 38.80},
    }
    distance = haversine_distance(1, 2, coordinates)
    # 0.1 degree of latitude is roughly 11.1 km, i.e. tens of thousands of
    # meters, not kilometers; the magnitude verifies the unit.
    assert 11_000.0 < distance < 11_200.0


def test_latitude_and_longitude_fields_interpreted_correctly():
    coordinates = {
        1: {"lat": 8.90, "lng": 38.80},
        2: {"lat": 8.91, "lng": 38.80},
        3: {"lat": 8.90, "lng": 38.81},
    }
    lat_step = haversine_distance(1, 2, coordinates)
    lng_step = haversine_distance(1, 3, coordinates)
    # Both steps are a tenth of a degree; near this latitude the longitude
    # step is slightly shorter by cos(latitude) < 1.
    assert lat_step > lng_step
    assert lng_step == pytest.approx(lat_step * math.cos(math.radians(8.90)), rel=1e-6)


def test_missing_coordinates_raise_value_error():
    coordinates = {1: {"lat": 8.90, "lng": 38.80}}  # Node 2 absent.
    with pytest.raises(ValueError):
        haversine_distance(1, 2, coordinates)


def test_invalid_coordinate_ranges_raise_value_error():
    coordinates = {1: {"lat": 95.0, "lng": 38.80}, 2: {"lat": 8.90, "lng": 38.80}}
    with pytest.raises(ValueError):
        haversine_distance(1, 2, coordinates)


def test_goal_heuristic_modes():
    coordinates = {1: {"lat": 8.90, "lng": 38.80}, 3: {"lat": 8.95, "lng": 38.85}}

    heuristic, mode = make_goal_heuristic(coordinates, 3)
    assert mode == "haversine"
    assert heuristic(1) == pytest.approx(haversine_distance(1, 3, coordinates))
    assert heuristic(3) == 0.0
    assert heuristic(2) == 0.0  # Missing node coordinates fall back to zero.

    zero_heuristic, zero_mode = make_goal_heuristic(coordinates, 99)
    assert zero_mode == "zero-fallback"
    assert zero_heuristic(1) == 0.0
