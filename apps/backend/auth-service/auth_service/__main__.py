from aurora_common.runtime import serve

from auth_service import SERVICE_NAME
from auth_service.main import create_app
from auth_service.settings import AuthSettings

if __name__ == "__main__":
    serve(SERVICE_NAME, AuthSettings, create_app)
