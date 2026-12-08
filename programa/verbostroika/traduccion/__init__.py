"""Traducción al español: tres motores intercambiables, con caché en la base.

- `claude`  : API de Anthropic. La mejor para discurso político (matiz, ironía,
              citas). Necesita clave propia y se paga por uso.
- `deepl`   : API de DeepL. Muy buena y con plan gratuito de 500.000
              caracteres por mes. Necesita clave.
- `argos`   : Argos Translate, traduce sin internet y sin límite ni costo.
              Hay que instalarlo una vez (INSTALAR_TRADUCTOR_SIN_INTERNET.bat).
- `ninguno` : no traduce; la app muestra el original en inglés.

Ningún motor manda el texto a ningún lado salvo al servicio elegido por el
usuario, y la clave nunca viaja a otro destino.
"""

from __future__ import annotations

from .motores import (
    MOTORES,
    ErrorDeTraduccion,
    Traductor,
    obtener,
    traducir_bloques,
)

__all__ = [
    "MOTORES",
    "ErrorDeTraduccion",
    "Traductor",
    "obtener",
    "traducir_bloques",
]
