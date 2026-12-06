import numpy as np

from ouvivre import routing


def line_graph():
    """Nodes 0-1-2-3 on a line, 1 km apart, 60 km/h (1 min per edge). 2->3 is one-way. Node 4 is isolated."""
    x = np.array([0.0, 1000, 2000, 3000, 9000])
    y = np.zeros(5)
    u = np.array([0, 1, 1, 2, 2])
    v = np.array([1, 0, 2, 1, 3])
    return routing.build(x, y, u, v, np.full(5, 60.0), min_component=1)


def test_nearest_of_two_sources():
    g = line_graph()
    # amenities at nodes 0 and 2: node 1 is 1 min from both, node 0 is 0 min
    m = routing.nearest_minutes(g, np.array([0, 1, 2]), np.array([[0.0, 0], [2000, 0]]))
    assert m.tolist() == [0, 1, 0]


def test_one_way_respected():
    g = line_graph()
    # amenity at node 3: node 2 reaches it (2->3), node 3 cannot leave towards 2 but is the amenity itself
    m = routing.nearest_minutes(g, np.array([2, 1, 3]), np.array([[3000.0, 0]]))
    assert m.tolist() == [1, 2, 0]
    # amenity at node 2: node 3 cannot drive back against the one-way
    m = routing.nearest_minutes(g, np.array([3]), np.array([[2000.0, 0]]))
    assert np.isnan(m[0])


def test_unreachable_and_no_amenity():
    g = line_graph()
    assert np.isnan(routing.nearest_minutes(g, np.array([4]), np.array([[0.0, 0]]))[0])
    assert np.isnan(routing.nearest_minutes(g, np.array([0]), np.empty((0, 2)))[0])


def test_speed_and_direction_tags():
    assert routing.speed_kmh({"highway": "residential"}) == 25
    assert routing.speed_kmh({"highway": "primary", "maxspeed": "90"}) == 72
    assert routing.speed_kmh({"highway": "primary", "maxspeed": "FR:urban"}) == 65
    assert routing.direction({"highway": "motorway"}) == 1
    assert routing.direction({"highway": "primary", "junction": "roundabout"}) == 1
    assert routing.direction({"highway": "residential", "oneway": "-1"}) == -1
    assert routing.direction({"highway": "residential"}) == 0
