# DoubleSided

Aplicación de escritorio para intercalar las dos pasadas de un escáner de una sola cara. Los documentos se procesan en el equipo.

## Idioma

Al arrancar, DoubleSided utiliza el idioma principal de la interfaz del sistema. Admite español, inglés, chino simplificado, hindi, árabe, francés, bengalí, italiano, alemán y portugués, incluidas las variantes regionales. Para otros idiomas utiliza el inglés. El sufijo del archivo sigue el idioma de la interfaz. Por ejemplo, se usa `_unido` en español, `_merged` en inglés y `_fusionné` en francés.

## Uso

1. Arrastra los anversos a **Cara A** y los reversos a **Cara B**. También puedes pulsar cada zona para elegir un archivo. Usa la × para quitarlo.
2. Comprueba el número de páginas. Si faltan reversos en blanco, vuelve a escanear sin omitir páginas vacías. Ambas pasadas deben tener la misma cantidad de páginas y corresponder a las mismas hojas.
3. Deja marcada **Invertir orden** si el último reverso escaneado corresponde al primer anverso. Con tres hojas se obtiene A1, B3, A2, B2, A3, B1. Desmarca la opción para obtener A1, B1, A2, B2, A3, B3. Esta opción solo cambia el orden, sin girar las páginas.
4. Si los reversos están cabeza abajo, marca **Girar 180º**. El giro se aplica solo al resultado y funciona con ambos órdenes. Por defecto está desactivado.
5. Pulsa **Unir**. Cuando el contador muestre **Terminado**, pulsa **Abrir PDF** para ver el resultado. Puedes consultar la ruta completa dejando el puntero sobre el botón.

En español, para una cara A llamada `Facturas.pdf`, se crea `Facturas_unido.pdf` en la misma carpeta. Si el nombre está ocupado, se añade `_2`, `_3` y así sucesivamente. Los originales se conservan.

Pensado para escaneos. Se copian las páginas sin rasterizarlas. Se rechazan archivos cifrados o vacíos. Puedes utilizar el mismo PDF en ambas caras. No se garantiza la conservación de firmas digitales, formularios o marcadores. Los PDF grandes pueden requerir bastante memoria.

## Ejecutar desde el código

Desde la raíz del proyecto, con Python 3.12 de 64 bits, crea y activa un entorno virtual.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS y Linux**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```

**En los tres sistemas**

```sh
python -m pip install -r requirements.txt
python src/main.py
python -m unittest discover -s tests -v
```

## Crear un ejecutable

Con el entorno activo, ejecuta en cada sistema de destino:

```sh
python -m pip install -r requirements-build.txt
python build.py
```

| Sistema | Archivo generado |
| --- | --- |
| Windows | `dist/DoubleSided.exe` |
| macOS | `dist/DoubleSided.app` |
| Linux | `dist/DoubleSided` |

La aplicación empaquetada incluye Python. En Linux se necesitan las bibliotecas de escritorio que utiliza Qt. Para Ubuntu consulta los paquetes del flujo de compilación. Compila en la distribución más antigua que quieras admitir y para la arquitectura de destino.

## Compilación automática en GitHub

Cada push a cualquier rama o etiqueta ejecuta las pruebas y compila en Windows, macOS y Linux de forma independiente. También puedes iniciar el flujo desde **Actions → Compilar DoubleSided → Run workflow**.

Para descargar los paquetes, abre [Compilar DoubleSided](https://github.com/pgilfernandez/DoubleSided/actions/workflows/build.yml), selecciona la ejecución correspondiente al commit y busca **Artifacts**. Extrae el ZIP de GitHub y, en macOS o Linux, descomprime también el paquete que contiene.

En Mac, consulta **Acerca de este Mac** para elegir la descarga.

| Procesador | Artefacto | Paquete |
| --- | --- | --- |
| Apple Silicon | DoubleSided-macOS-ARM64 | DoubleSided-macOS.zip |
| Intel | DoubleSided-macOS-X64 | DoubleSided-macOS-Intel.zip |

La versión Intel usa PySide6 6.9.3 y tiene como objetivo macOS 12.0 Monterey. El flujo compila en macOS 15 Intel y comprueba la arquitectura y la versión mínima declarada por los binarios. La ejecución en Monterey se debe verificar en ese sistema.

Los paquetes quedan asociados a la ejecución. El flujo no publica una release ni incluye firma con certificado de desarrollador o notarización de Apple.
