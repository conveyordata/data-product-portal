import factory

from app.data_products.governance.model import GovernanceRun


class GovernanceRunFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = GovernanceRun
