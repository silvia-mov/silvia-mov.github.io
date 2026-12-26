# Comercio exterior de Paraguay, en datos abiertos

Página principal del portafolio: **[silvia-mov.github.io](https://silvia-mov.github.io/)**

| Página | Qué tiene | Repositorio |
|---|---|---|
| [El comercio exterior de Paraguay en gráficos](https://silvia-mov.github.io/graficos/) | Gráficos interactivos: a quién se le vende, con qué acuerdo y cuánto vale cada preferencia | este repositorio (`graficos/`) |
| [Comercio exterior por acuerdo comercial](https://silvia-mov.github.io/comercio-exterior-paraguay-acuerdos/) | Cuánto comercio usa de verdad cada acuerdo, 2011–2026 (DNIT, VUE, BCP, UN Comtrade) | [comercio-exterior-paraguay-acuerdos](https://github.com/silvia-mov/comercio-exterior-paraguay-acuerdos) |
| [Datos de aduana, explicados](https://silvia-mov.github.io/comercio-exterior-paraguay-acuerdos/aduana.html) | Cómo leer los despachos y archivos por año para descargar | [dnit-datos-anuales](https://github.com/silvia-mov/dnit-datos-anuales) (datos) |
| [Políticas industriales y exportaciones](https://silvia-mov.github.io/paraguay-exports-industrial-policy/) | Tesis: subsidios de los socios y exportaciones paraguayas, 2012–2022 | [paraguay-exports-industrial-policy](https://github.com/silvia-mov/paraguay-exports-industrial-policy) |
| [Normas del MERCOSUR (Commun[ia])](https://silvia-mov.github.io/normativa-mercosur/) | Decisiones, resoluciones y directivas 1991–2026 en texto, con buscador y asistente | [normativa-mercosur](https://github.com/silvia-mov/normativa-mercosur) |
| [Nomenclatura Común del MERCOSUR](https://silvia-mov.github.io/nomenclaturas-y-correlaciones-del-mercosur/) | Versiones de la NCM 2002–2026 y correlaciones encadenadas | [nomenclaturas-y-correlaciones-del-mercosur](https://github.com/silvia-mov/nomenclaturas-y-correlaciones-del-mercosur) |
| [Listas de la nomenclatura](https://silvia-mov.github.io/nomenclaturas-y-correlaciones-del-mercosur/listas.html) | Bienes de capital, informática, excepciones y materias primas, 2018–2026 | mismo repositorio |
| [Textos de los acuerdos comerciales](https://silvia-mov.github.io/textos-acuerdos-paraguay/) | Textos, anexos y preferencias de los acuerdos de Paraguay | [textos-acuerdos-paraguay](https://github.com/silvia-mov/textos-acuerdos-paraguay) |

## Qué hay en este repositorio

- `index.html`: la página principal; `graficos/`: la página de gráficos y los datos de cada gráfico (CSV y Excel).
- `graficos_datawrapper.py`: crea y actualiza los gráficos de Datawrapper.
- `tarjetas/hacer_tarjetas.py`: genera las imágenes de las tarjetas y las miniaturas para compartir.
- `sitemap.xml` y `robots.txt`: para los buscadores.

Proyecto independiente de datos abiertos, elaborado con datos públicos. No representa ni cuenta con el respaldo de
ninguna institución ni gobierno.

## Buscador de todo el sitio

`buscador/buscador.js` agrega el botón «Buscar en el sitio» en todas las páginas. Busca en `buscador/indice.json`,
que tiene el texto visible de cada sección de todas las páginas. Cuando cambia el texto de una página, se vuelve a armar
el índice con los repositorios bajados en una misma carpeta:

```bash
python buscador/armar_indice.py <carpeta con los repositorios> buscador/indice.json
```
