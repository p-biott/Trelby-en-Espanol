# Trelby en Español (`v2.4.16-es`)

> *No soy programador. Soy un director de cine que necesitaba una herramienta libre para escribir guiones en nuestro idioma sin tener que rendirse al inglés ni a los anglicismos de siempre. Si escribimos cine en español, nuestras herramientas también tienen que hablar español.*

Adaptación de **Trelby** pensada para escribir guiones cinematográficos en español de forma rápida, libre y sin fricciones, manteniendo la compatibilidad con el formato original de Trelby (`.trelby`) y el idioma inglés disponible en un clic.

---

## Qué incluye esta versión

- **Interfaz completa en español:** menús, barra lateral, diálogos, reportes, configuraciones, carátula por defecto y transiciones de autocompletado (`CORTA A:`, `FUNDE A NEGRO`, `DISUELVE A:`, etc.).
- **Cambio de idioma en vivo (Español ↔ Inglés):** desde `Archivo → Configuración → Idioma` (o el ícono de engranaje en la barra lateral) podés alternar entre **Español** y **English** sin cerrar tu guion. La preferencia se guarda automáticamente.
- **Corrector ortográfico en español e inglés:** diccionario en español (`dict_es.dat.gz`) incluido y cambio automático al diccionario en inglés (`dict_en.dat.gz`) al cambiar el idioma.
- **Soporte de tildes y teclado en español sobre GTK3:** entrada correcta de caracteres acentuados, `ñ` y combinaciones con `AltGr`.
- **Numeración automática de escenas (`01`, `02`, ...):** numeración de escenas con formato de dos dígitos en pantalla y exportación PDF.
- **Endurecimiento de seguridad en importación:** protección contra entidades externas/red en archivos XML (`.fdx`, `.astx`, `.fadein`, `.celtx`) y límite de tamaño al abrir archivos comprimidos.

---

## Cómo ejecutarlo en Linux (Flatpak)

Esta versión corre directamente sobre el entorno de dependencias del Flatpak oficial de Trelby (`org.trelby.Trelby`):

1. Instalar el Flatpak base de Trelby (si todavía no lo tenés):
   ```bash
   flatpak install flathub org.trelby.Trelby
   ```
2. Clonar este repositorio:
   ```bash
   git clone https://github.com/p-biott/Trelby-en-Espanol.git
   cd Trelby-en-Espanol
   ```
3. Ejecutar el lanzador:
   ```bash
   ./trelby-es
   ```

*(También podés crear un lanzador de escritorio apuntando al script `trelby-es` de la carpeta clonada.)*

---

## Ejecución directa con Python 3

Si ya tenés Python 3, `wxPython` (4.x), `lxml` y `reportlab` instalados en tu sistema:

```bash
python3 run_trelby_es.py
```

---

## Licencia y créditos

Basado en el proyecto original [Trelby](https://www.trelby.org/) (software libre bajo licencia **GPL v2**).
