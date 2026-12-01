# -*- coding: utf-8 -*-
from . import models
from . import wizards
from . import reports
# La ruta HTTP pública de la versión 16 se deshabilita de forma intencional:
# permitía intentar imprimir el catálogo entero sin autenticación y devolvía
# una acción de Odoo, no un archivo PDF. La impresión se hace en el backend.
