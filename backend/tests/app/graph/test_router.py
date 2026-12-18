from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataProductTypeFactory,
    DatasetRoleAssignmentFactory,
    DomainFactory,
    ExplorationFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/graph"


class TestGraphRouter:
    def test_get_graph_data(self, client):
        domain = DomainFactory()
        data_product = DataProductFactory(domain=domain)
        exp = ExplorationFactory(domain=domain)
        dataset = OutputPortFactory(data_product=data_product)
        InputPortFactory(output_port=dataset, consuming_abstract_data_product=exp)
        TechnicalAssetFactory(owner=data_product)
        response = client.get(ENDPOINT)
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 0
        assert len(response.json()["nodes"]) == 1
        for node in response.json()["nodes"]:
            assert node["data"]["domain_id"] == str(domain.id)
            assert node["data"]["domain"] == domain.name

    def test_get_graph_data__filters_hidden_data_product(self, client):
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.get(ENDPOINT)
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 0
        assert len(response.json()["nodes"]) == 1

    def test_get_graph_data__filters_edges_to_hidden_data_product(self, client):
        """Regression test: an edge must not reference a data product that got
        filtered out of the nodes, since that produces a dangling edge the
        frontend graph can't render.
        """
        producer = DataProductFactory()
        output_port = OutputPortFactory(data_product=producer)
        hidden_consumer = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        InputPortFactory(
            output_port=output_port, consuming_abstract_data_product=hidden_consumer
        )

        response = client.get(ENDPOINT)
        assert response.status_code == 200, response.text

        node_ids = {node["data"]["id"] for node in response.json()["nodes"]}
        assert str(hidden_consumer.id) not in node_ids
        for edge in response.json()["edges"]:
            assert edge["source"] in node_ids
            assert edge["target"] in node_ids

    def test_get_graph_data__filters_private_output_ports(self, client):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_QUERY_STATS],
        )
        DatasetRoleAssignmentFactory(
            output_port_id=output_port.id,
            user_id=user.id,
            role_id=role.id,
        )
        response = client.get(ENDPOINT, params={"output_port_nodes_enabled": "true"})
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 1, (
            "We expect 1 edge between the data product and the accessible private output port"
        )
        assert len(response.json()["nodes"]) == 3, (
            "We expect 2 nodes 2 data products and 1 output port"
        )

    def test_get_graph_data_include_output_ports(self, client):
        domain = DomainFactory()
        data_product = DataProductFactory(domain=domain)
        exp = ExplorationFactory(domain=domain)
        dataset = OutputPortFactory(data_product=data_product)
        InputPortFactory(output_port=dataset, consuming_abstract_data_product=exp)
        TechnicalAssetFactory(owner=data_product)
        response = client.get(ENDPOINT, params={"output_port_nodes_enabled": "true"})
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 1
        assert len(response.json()["nodes"]) == 2
        for node in response.json()["nodes"]:
            assert node["data"]["domain_id"] == str(domain.id)
            assert node["data"]["domain"] == domain.name

    def test_get_graph_data_include_explorations(self, client):
        domain = DomainFactory()
        data_product = DataProductFactory(domain=domain)
        exp = ExplorationFactory(domain=domain)
        dataset = OutputPortFactory(data_product=data_product)
        InputPortFactory(output_port=dataset, consuming_abstract_data_product=exp)
        response = client.get(ENDPOINT, params={"exploration_nodes_enabled": "true"})
        assert response.status_code == 200, response.text
        assert len(response.json()["nodes"]) == 2

    def test_get_graph_data_include_output_ports_and_explorations(self, client):
        domain = DomainFactory()
        data_product = DataProductFactory(domain=domain)
        exp = ExplorationFactory(domain=domain)
        dataset = OutputPortFactory(data_product=data_product)
        InputPortFactory(output_port=dataset, consuming_abstract_data_product=exp)
        response = client.get(
            ENDPOINT,
            params={
                "output_port_nodes_enabled": "true",
                "exploration_nodes_enabled": "true",
            },
        )
        assert response.status_code == 200, response.text
        assert len(response.json()["nodes"]) == 3

    def test_get_graph_data_single_consumer_show_output_ports(self, client):
        data_product_1 = DataProductFactory()
        dataset = OutputPortFactory(data_product=data_product_1)
        data_product_2 = DataProductFactory()
        InputPortFactory(
            consuming_abstract_data_product=data_product_2, output_port=dataset
        )
        response = client.get(ENDPOINT, params={"output_port_nodes_enabled": "true"})
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 2
        assert len(response.json()["nodes"]) == 3

    def test_get_graph_data_single_consumer(self, client):
        data_product_1 = DataProductFactory()
        dataset = OutputPortFactory(data_product=data_product_1)
        data_product_2 = DataProductFactory()
        InputPortFactory(
            consuming_abstract_data_product=data_product_2, output_port=dataset
        )
        response = client.get(ENDPOINT)
        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 1
        assert len(response.json()["nodes"]) == 2

    def test_data_products_only_arrow_points_producer_to_consumer(self, client):
        """Arrow should point from producer to consumer in Data Products only view."""
        producer = DataProductFactory()
        dataset = OutputPortFactory(data_product=producer)
        consumer = DataProductFactory()
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=dataset)
        response = client.get(ENDPOINT, params={"output_port_nodes_enabled": "false"})
        assert response.status_code == 200, response.text
        edge = response.json()["edges"][0]
        assert edge["source"] == str(producer.id), (
            "Edge source should be the producer (dataset owner)"
        )
        assert edge["target"] == str(consumer.id), (
            "Edge target should be the consumer (dataset reader)"
        )

    def test_get_graph_data__filters_by_data_product_types(self, client):
        type_a = DataProductTypeFactory()
        type_b = DataProductTypeFactory()
        type_c = DataProductTypeFactory()
        dp_a = DataProductFactory(type=type_a)
        dp_b = DataProductFactory(type=type_b)
        DataProductFactory(type=type_c)
        OutputPortFactory(data_product=dp_a)
        OutputPortFactory(data_product=dp_b)

        response = client.get(
            ENDPOINT, params={"data_product_type_ids": [str(type_a.id)]}
        )
        assert response.status_code == 200, response.text
        assert {n["id"] for n in response.json()["nodes"]} == {str(dp_a.id)}

        response = client.get(
            ENDPOINT,
            params={"data_product_type_ids": [str(type_a.id), str(type_b.id)]},
        )
        assert {n["id"] for n in response.json()["nodes"]} == {
            str(dp_a.id),
            str(dp_b.id),
        }

        response = client.get(ENDPOINT)
        assert len(response.json()["nodes"]) == 3

    def test_get_graph_data__type_filter_with_output_ports(self, client):
        type_a = DataProductTypeFactory()
        dp_a = DataProductFactory(type=type_a)
        dp_b = DataProductFactory()
        port_a = OutputPortFactory(data_product=dp_a)
        OutputPortFactory(data_product=dp_b)
        InputPortFactory(output_port=port_a, consuming_abstract_data_product=dp_b)

        response = client.get(
            ENDPOINT,
            params={
                "data_product_type_ids": [str(type_a.id)],
                "output_port_nodes_enabled": "true",
            },
        )
        assert response.status_code == 200, response.text
        node_ids = {n["id"] for n in response.json()["nodes"]}
        assert node_ids == {str(dp_a.id), str(port_a.id)}
        assert len(response.json()["edges"]) == 1
