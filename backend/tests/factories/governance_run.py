from app.data_products.governance.model import GovernanceRun

from .model_factory import ModelFactory


class GovernanceRunFactory(ModelFactory[GovernanceRun]):
    class Meta:
        model = GovernanceRun
