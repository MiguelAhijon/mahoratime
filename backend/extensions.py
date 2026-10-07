from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect


# Protección CSRF para formularios POST.
csrf = CSRFProtect()


# Limita peticiones según la dirección IP del cliente.
# No ponemos límites globales: los aplicaremos únicamente
# a las rutas sensibles que nos interesen.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)