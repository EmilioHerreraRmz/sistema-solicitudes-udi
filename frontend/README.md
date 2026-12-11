# Frontend – Sistema de solicitudes UDI

React 19 + TypeScript + Vite + Tailwind CSS 4.

## Arrancar

Con Docker y la API encendidos (ver `../backend/README.md`):

```
npm install
npm run dev
```

Abre http://localhost:5173. Las llamadas a `/api` se reenvían a la API en `http://localhost:8000`.

En desarrollo, la pantalla de acceso permite entrar como cualquier usuario de prueba.
El botón de Google aparece al definir `VITE_GOOGLE_CLIENT_ID` en `.env.local`.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `src/api/` | Cliente HTTP y tipos de la API |
| `src/auth/Sesion.tsx` | Sesión del usuario (token, datos, cerrar sesión) |
| `src/componentes/` | Piezas reutilizables y la estructura de las pantallas |
| `src/paginas/` | Pantallas: acceso, perfil, asistente, mis solicitudes |
| `src/index.css` | Colores de ESCOM (`escom-*`, `turquesa-*`) |
