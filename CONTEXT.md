# CONTEXT.md

## 1. Información General del Proyecto
* **Título:** Sistema Inteligente para la Gestión de Solicitudes de Servicios Académicos y Administrativos de la Unidad de Informática mediante Inteligencia Artificial[cite: 2, 4].
* **Trabajo Terminal No.:** 27-1-0015[cite: 4].
* **Alumno:** Herrera Ramírez Emilio Alejandro[cite: 2, 4].
* **Objetivo Principal:** Desarrollar un sistema inteligente para la gestión de solicitudes que, mediante la integración de técnicas de Inteligencia Artificial y Procesamiento de Lenguaje Natural, identifique las necesidades de los usuarios, brinde orientación y genere solicitudes estructuradas[cite: 2].

## 2. Servicios Prioritarios (Prueba de Concepto - PoC)
El sistema gestionará inicialmente los 3 servicios de mayor demanda operativa en la UDI[cite: 4]:
* **1. Gestión y Recuperación de Cuentas de Correo Institucional:** Requiere boleta/empleado, correo alterno y teléfono[cite: 4]. Exige como evidencia la credencial IPN o INE en formato PDF/JPG[cite: 4]. Valida que el solicitante tenga estatus activo en ESCOM[cite: 4].
* **2. Préstamo de Laptops:** Requiere boleta, asignatura, docente a cargo y horario[cite: 4]. Exige como evidencia la credencial IPN vigente en formato PDF/JPG[cite: 4]. Valida que el usuario no presente adeudos previos en la UDI o en la Biblioteca[cite: 4].
* **3. Soporte Técnico / Redes:** Requiere ubicación/laboratorio, IP/equipo y descripción de la falla[cite: 4]. Exige como evidencia una captura de pantalla del error en formato PNG/JPG[cite: 4]. Valida que se trate de un equipo institucional o red ESCOM[cite: 4].

## 3. Reglas de Negocio y Extracción de Datos
* **Campos obligatorios:** Toda solicitud generada debe contener nombre completo, número de boleta/empleado, correo institucional o alternativo, número telefónico, categoría del servicio y descripción detallada del problema[cite: 4].
* **Archivos adjuntos:** Se autoriza la subida de evidencias digitales (identificaciones oficiales y capturas de pantalla)[cite: 4]. Los formatos permitidos son PDF, JPG y PNG, con un límite de tamaño por archivo de 5 MB a 10 MB[cite: 4].

## 4. Ciclo de Vida del Ticket (5 Estados)
Se definieron 5 estados estandarizados para el seguimiento de los tickets desde su recepción hasta su cierre[cite: 4]:
1. **Recibida / Pendiente:** Solicitud estructurada generada por la IA y registrada en el sistema[cite: 4].
2. **En Revisión / Diagnóstico:** Ticket asignado a un técnico de la UDI para validación documental o técnica[cite: 4].
3. **En Proceso:** Trámite o soporte en ejecución activa por el personal operativo[cite: 4].
4. **Concluida / Resuelta:** Servicio otorgado satisfactoriamente y notificado al solicitante[cite: 4].
5. **Cancelada / Rechazada:** Solicitud desestimada por falta de requisitos, documentación inválida o adeudos[cite: 4].

## 5. Perfiles y Roles de Usuario
Se establecen 4 roles diferenciados en la plataforma[cite: 4]:
* **Solicitante (Alumno / Docente):** Interactúa con la IA, confirma la solicitud y monitorea el avance de sus tickets[cite: 4].
* **Jefe de la UDI (Administrador):** Administra la Base de Conocimiento, asigna roles, supervisa métricas globales y gestiona el personal[cite: 4].
* **Técnicos / Administradores de Red y Equipo (Personal Operativo):** Diagnostican, atienden y concluyen las solicitudes asignadas[cite: 4].
* **Auxiliares / Prestadores de Servicio Social:** Apoyo en atención de primer nivel y verificación de requisición de equipos[cite: 4].

## 6. Autenticación, Seguridad y Diseño UI
* **Autenticación:** Se gestionará mediante Single Sign-On (SSO) con Google Workspace utilizando las cuentas con dominio @alumno.ipn.mx y @ipn.mx[cite: 4].
* **Compatibilidad de Dispositivos:** La interfaz web debe ser totalmente responsiva (Mobile + Desktop)[cite: 4, 5].
* **Identidad Visual (ESCOM):** El diseño utilizará Azul Oscuro (#1B365D o #0B192C) como color principal para cabeceras y botones primarios, y Azul Turquesa (#00A3E0, #00B5E2 o #00D2C8) como color complementario para resaltar estados activos y elementos gráficos[cite: 5].