from app.shared.schema import ORMModel


class GCPEnvironmentPlatformConfiguration(ORMModel):
    project_id: str
