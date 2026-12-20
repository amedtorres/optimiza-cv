# Optimiza CV

Herramienta en Python con interfaz web local y modo de línea de comandos para comparar un CV con los requisitos de una oferta de trabajo y mostrar qué requisitos tienen evidencia textual en el CV.

## Estado

MVP en desarrollo.

## Alcance del MVP

- Recibe el texto del CV y los requisitos de la oferta, escritos uno por línea.
- Indica qué requisitos encuentra y cuáles no.
- Para cada coincidencia, muestra el texto del CV que sirve como evidencia.
- Compara texto de forma determinista, ignorando mayúsculas y diferencias de espacios.
- No modifica ni genera una versión nueva del CV.

## Uso

Para instalar Streamlit e iniciar la interfaz web local:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

La interfaz solo escucha en `127.0.0.1` y el uso de telemetría de Streamlit está desactivado. Introduce el CV y los requisitos en sus áreas respectivas, cada uno una entrada por línea, y selecciona **Comparar**. Los resultados muestran por separado la evidencia encontrada y los requisitos sin coincidencia.

### Coincidencia semántica local opcional

La comparación determinista se ejecuta primero y permanece sin cambios. En la interfaz web, solo los requisitos que no coincidan de forma determinista se pueden consultar con Ollama local. La aplicación valida que cualquier evidencia semántica aceptada sea una frase literal del texto original del CV. Si Ollama no está disponible o devuelve una respuesta inválida, se conservan las coincidencias deterministas y el estado muestra una advertencia.

Instala Ollama desde [ollama.com/download](https://ollama.com/download) y, en una terminal, descarga el modelo una sola vez:

```bash
ollama pull llama3.2:1b
```

Inicia el servicio local (si no se inició automáticamente con la aplicación de Ollama):

```bash
ollama serve
```

Con el servicio activo, inicia la app con `streamlit run app.py`. Para usar otro modelo ya instalado localmente, establece `OLLAMA_MODEL` antes de iniciar Streamlit:

```bash
OLLAMA_MODEL=llama3.2:1b streamlit run app.py
```

La aplicación solo llama a `http://127.0.0.1:11434/api/generate`; no usa servicios en la nube ni envía el CV a terceros. La aplicación no incorpora telemetría de modelo ni de API. No descarga modelos automáticamente: Ollama y la descarga de modelos se administran por separado.

Para usar la funcionalidad por línea de comandos, pasa `--cli` y proporciona la entrada mediante tubería (pipe), usando los dos marcadores de sección:

```text
=== CV ===
Python developer
=== JOB REQUIREMENTS ===
Python
=== END REQUIREMENTS ===
``` 

```bash
cat entrada.txt | python3 cv_match.py --cli
```

El modo `--cli` requiere esos marcadores y no inicia la interfaz web. El modo CLI usa únicamente la biblioteca estándar de Python. La aplicación solo mantiene los textos en memoria y no crea ningún archivo.

## Limitaciones

La coincidencia determinista es literal: normaliza mayúsculas y espacios, pero no interpreta significado ni detecta sinónimos por sí sola. Como complemento opcional, la interfaz web puede usar Ollama local para reconocer equivalencias semánticas únicamente en los requisitos que no tuvieron coincidencia determinista; estos resultados no están garantizados y solo se aceptan si el modelo devuelve una cita que sea una subcadena exacta del CV. Si Ollama no está disponible, la aplicación conserva los resultados deterministas y muestra una advertencia.

Una coincidencia indica que se encontró evidencia textual, no que la persona cumpla automáticamente el requisito. Revisa los resultados antes de tomar decisiones.

## Privacidad

- El análisis se realiza localmente.
- El CV y la oferta se mantienen en memoria durante la ejecución; la aplicación no los guarda en disco.
- Si la comparación semántica está habilitada mediante Ollama, el CV y cada requisito pendiente se envían únicamente al servicio Ollama en `127.0.0.1`; no se envían a servicios externos.
- La aplicación no usa telemetría de modelo ni de API. Ollama es un servicio local independiente que se ejecuta bajo la configuración del usuario.
- No introduzcas datos personales en pruebas o ejemplos compartidos.

## Tecnologías

- Python
- Biblioteca estándar de Python
- Streamlit para la interfaz web
- Ollama local opcional para coincidencias semánticas en la interfaz web
- `unittest` para las pruebas

No se requiere un modelo de IA para las coincidencias deterministas ni para el modo CLI. La coincidencia semántica opcional usa un modelo Ollama local y no requiere APIs externas.

## Desarrollo

Crea y activa un entorno virtual con Python e instala las dependencias:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Ejecuta las pruebas:

```bash
python -m unittest discover -s tests -v
```


## Desarrollo con Squad

Este repositorio utiliza Squad para practicar la coordinación de agentes durante el desarrollo. Squad ayuda a organizar tareas de implementación y pruebas; no forma parte de la aplicación ni se necesita para ejecutarla.