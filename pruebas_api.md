# Resultados de pruebas de la API

- Fecha: 2026-12-10
- Base URL: `http://127.0.0.1:8000`
- Ejecucion: requests HTTP contra Django `runserver`, siguiendo el orden de `productos.postman_collection.json`.
- Autenticacion: superusuario temporal creado solo para la prueba; se obtuvo el JWT mediante `/api/token/`.

| Prueba | Metodo y ruta | Esperado | Obtenido | Resultado |
|---|---|---:|---:|---|
| Obtener token de superusuario | `POST /api/token/` | 200 | 200 | PASS |
| Listado publico | `GET /api/productos/` | 200 | 200 | PASS |
| Crear producto valido | `POST /api/productos/` | 201 | 201 | PASS |
| Detalle existente | `GET /api/productos/{id}/` | 200 | 200 | PASS |
| Detalle inexistente | `GET /api/productos/0/` | 404 | 404 | PASS |
| Crear producto con stock negativo | `POST /api/productos/` | 400 | 400 | PASS |
| Actualizar stock con JWT | `PATCH /api/productos/{id}/` | 200 | 200 | PASS |
| Intentar escribir sin token | `POST /api/productos/` | 401 | 401 | PASS |
| Eliminar producto con JWT | `DELETE /api/productos/{id}/` | 204 | 204 | PASS |

## Comprobaciones de respuesta

- La obtencion de token devolvio `access` y `refresh`.
- El listado devolvio un arreglo JSON; el detalle devolvio el ID solicitado.
- La validacion del producto invalido incluyo el error del campo `stock`.
- El PATCH devolvio el stock actualizado a `3`.
- El superusuario temporal, el producto de prueba y sus tokens fueron eliminados al terminar.

Resultado: **9 de 9 requests pasaron; los codigos obtenidos coinciden con los esperados.** No fue necesario modificar la API ni la coleccion.

Nota: el primer intento del cliente local se interrumpio porque adjunto un body vacio a una solicitud GET. Se corrigio el cliente de prueba (no la API) y se repitio la coleccion completa por HTTP; la tabla refleja esa ejecucion completa.
