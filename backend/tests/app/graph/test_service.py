"""
Tests for graph service to ensure enum values are correctly compared with SQL query results.

The bug: PostgreSQL returns enum values as uppercase strings (e.g., 'APPROVED'),
but DecisionStatus enum values are lowercase (e.g., 'approved').
The fix: Use DecisionStatus.APPROVED.name (uppercase) instead of the enum object directly.
"""

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.authorization.role_assignments.enums import DecisionStatus
from app.graph.service import GraphService
from tests.factories import (
    DataProductFactory,
    DataProductTypeFactory,
    ExplorationFactory,
    InputPortFactory,
    OutputPortFactory,
    UserFactory,
)
from tests.session_util import as_user


class TestGraphServiceEnumMatching:
    """Tests to ensure enum comparisons work correctly with PostgreSQL enum values."""

    def test_graph_service_correctly_identifies_approved_links(self, session):
        """
        Test that the graph service correctly identifies approved links as animated.
        This verifies the fix for comparing SQL enum strings with Python enum values.
        """
        # Create data products with different statuses
        producer = DataProductFactory()
        dataset = OutputPortFactory(data_product=producer)
        consumer_approved = DataProductFactory()

        # Create links with different statuses
        InputPortFactory(
            consuming_abstract_data_product=consumer_approved,
            output_port=dataset,
            status=DecisionStatus.APPROVED,
        )

        with as_user(session, UserFactory().id):
            graph_data = GraphService(session).get_graph_data(
                output_port_nodes_enabled=True,
            )

        assert len(graph_data.edges) == 2

        # Check that only the approved link is animated
        animated_edges = [edge for edge in graph_data.edges if edge.animated]

        assert len(animated_edges) == 2

    def test_graph_service_correctly_identifies_pending_links(self, session):
        """
        Test that the graph service correctly identifies pending links as not animated.
        This verifies the fix for comparing SQL enum strings with Python enum values.
        """
        # Create data products with different statuses
        producer = DataProductFactory()
        dataset = OutputPortFactory(data_product=producer)
        consumer_pending = DataProductFactory()

        # Create links with different statuses
        InputPortFactory(
            consuming_abstract_data_product=consumer_pending,
            output_port=dataset,
            status=DecisionStatus.PENDING,
        )

        with as_user(session, UserFactory().id):
            graph_data = GraphService(session).get_graph_data(
                output_port_nodes_enabled=True,
            )

        # Check that only the approved link is animated
        animated_edges = [edge for edge in graph_data.edges if edge.animated]

        assert len(animated_edges) == 1

    def test_graph_service_correctly_identifies_denied_links(self, session):
        """
        Test that the graph service correctly identifies denied links as not animated.
        This verifies the fix for comparing SQL enum strings with Python enum values.
        """
        # Create data products with different statuses
        producer = DataProductFactory()
        dataset = OutputPortFactory(data_product=producer)
        consumer_denied = DataProductFactory()

        # Create links with different statuses
        InputPortFactory(
            consuming_abstract_data_product=consumer_denied,
            output_port=dataset,
            status=DecisionStatus.DENIED,
        )

        with as_user(session, UserFactory().id):
            graph_data = GraphService(session).get_graph_data(
                output_port_nodes_enabled=True,
            )

        # Check that only the approved link is animated
        animated_edges = [edge for edge in graph_data.edges if edge.animated]

        assert len(animated_edges) == 1


class TestGraphServiceProducerConsumerEdges:
    def test_get_graph_data__approved_input_port_edge_is_animated(self, session):
        producer = DataProductFactory()
        output_port = OutputPortFactory(data_product=producer)
        consumer = DataProductFactory()
        InputPortFactory(
            consuming_abstract_data_product=consumer,
            output_port=output_port,
            status=InputPortStatus.APPROVED,
        )

        with as_user(session, UserFactory().id):
            graph_data = GraphService(session).get_graph_data()

        assert [edge.animated for edge in graph_data.edges] == [True]

    def test_get_graph_data__pending_input_port_edge_is_not_animated(self, session):
        producer = DataProductFactory()
        output_port = OutputPortFactory(data_product=producer)
        consumer = DataProductFactory()
        InputPortFactory(
            consuming_abstract_data_product=consumer,
            output_port=output_port,
            status=InputPortStatus.PENDING,
        )

        with as_user(session, UserFactory().id):
            graph_data = GraphService(session).get_graph_data()

        assert [edge.animated for edge in graph_data.edges] == [False]


class TestGraphServiceDataProductTypeFilter:
    def _setup(self):
        type_a = DataProductTypeFactory()
        type_b = DataProductTypeFactory()
        type_c = DataProductTypeFactory()
        dp_a = DataProductFactory(type=type_a)
        dp_b = DataProductFactory(type=type_b)
        dp_c = DataProductFactory(type=type_c)
        port_a = OutputPortFactory(data_product=dp_a)
        port_b = OutputPortFactory(data_product=dp_b)
        InputPortFactory(output_port=port_a, consuming_abstract_data_product=dp_b)
        InputPortFactory(output_port=port_b, consuming_abstract_data_product=dp_c)
        return type_a, type_b, type_c, dp_a, dp_b, dp_c, port_a, port_b

    def _graph(self, session, **kwargs):
        with as_user(session, UserFactory().id):
            return GraphService(session).get_graph_data(**kwargs)

    def test_single_type(self, session):
        type_a, _, _, dp_a, *_ = self._setup()
        graph = self._graph(session, data_product_type_ids=[type_a.id])
        assert {n.id for n in graph.nodes} == {dp_a.id}
        assert graph.edges == set()

    def test_several_types(self, session):
        type_a, type_b, _, dp_a, dp_b, *_ = self._setup()
        graph = self._graph(session, data_product_type_ids=[type_a.id, type_b.id])
        assert {n.id for n in graph.nodes} == {dp_a.id, dp_b.id}
        assert len(graph.edges) == 1

    def test_none_returns_everything(self, session):
        self._setup()
        assert len(self._graph(session).nodes) == 3
        assert len(self._graph(session, data_product_type_ids=None).nodes) == 3

    def test_with_output_ports(self, session):
        type_a, type_b, _, dp_a, dp_b, _, port_a, port_b = self._setup()
        graph = self._graph(
            session,
            output_port_nodes_enabled=True,
            data_product_type_ids=[type_a.id, type_b.id],
        )
        ids = {n.id for n in graph.nodes}
        assert ids == {dp_a.id, dp_b.id, port_a.id, port_b.id}
        for edge in graph.edges:
            assert edge.source in ids
            assert edge.target in ids
        assert len(graph.edges) == 3

    def test_explorations_are_kept(self, session):
        type_a, _, _, dp_a, _, _, port_a, _ = self._setup()
        exploration = ExplorationFactory()
        InputPortFactory(
            output_port=port_a, consuming_abstract_data_product=exploration
        )
        graph = self._graph(
            session,
            exploration_nodes_enabled=True,
            data_product_type_ids=[type_a.id],
        )
        assert {n.id for n in graph.nodes} == {dp_a.id, exploration.id}
        assert len(graph.edges) == 1
