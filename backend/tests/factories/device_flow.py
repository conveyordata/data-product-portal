from app.core.auth.device_flows.model import DeviceFlow
from tests.factories.model_factory import ModelFactory


class DeviceFlowFactory(ModelFactory[DeviceFlow]):
    class Meta:
        model = DeviceFlow
