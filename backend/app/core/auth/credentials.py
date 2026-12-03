from pydantic import BaseModel

from app.shared.schema import ApiDateTime


class AWSCredentials(BaseModel):
    AccessKeyId: str
    SecretAccessKey: str
    SessionToken: str
    Expiration: ApiDateTime
