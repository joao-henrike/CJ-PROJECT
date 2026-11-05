from aurora_common.runtime import serve

from accounts_api import SERVICE_NAME
from accounts_api.main import create_app
from accounts_api.settings import AccountsSettings

if __name__ == "__main__":
    serve(SERVICE_NAME, AccountsSettings, create_app)
