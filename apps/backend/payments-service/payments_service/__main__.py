from aurora_common.runtime import serve

from payments_service import SERVICE_NAME
from payments_service.main import create_app
from payments_service.settings import PaymentsSettings

if __name__ == "__main__":
    serve(SERVICE_NAME, PaymentsSettings, create_app)
