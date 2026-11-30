# Avance del conteo – Seccionales Ecuador 2026 (instrucciones para Claude)

**Tarea:** el usuario envía capturas del portal de resultados del CNE (elecciones2027.cne.gob.ec).
Con cada captura, agregar el corte a `avance.csv` y correr `python grafico_avance.py`,
que genera un PNG por contienda en `graficos/` (eje X = % de actas contabilizadas,
eje Y = % de votos válidos por candidato).

## Actualización automática (recomendado)
`python importar_primicias.py` descarga el JSON público que usa Primicias
(fuente CNE) y agrega un corte nuevo a todas las contiendas ya seguidas en
avance.csv (solo si el % de actas subió), luego regenera los gráficos.
Para seguir una contienda nueva, agregarla a la lista SEGUIR de importar_primicias.py
(y, si es alcaldía, sus electores en ELECTORES); luego revisar tildes de los nombres en avance.csv.
Ojo: para alcaldías, la fuente solo trae el % de actas provincial. El importador
estima el % del cantón = votos emitidos / (electores × 0,80). Los electores de cada
cantón están en el diccionario ELECTORES de importar_primicias.py (agregar los nuevos,
sacados del portal CNE).

## Formato de avance.csv
`dignidad,territorio,pct_actas,candidato,pct_validos`
- dignidad: `Alcaldía` o `Prefectura`
- territorio: cantón (alcaldía) o provincia (prefectura), p. ej. `Quito`, `Pichincha`
- pct_actas: el "% procesado" de la tarjeta AVANCE TOTAL (p. ej. 0.50)
- pct_validos: el porcentaje que aparece en cada barra (con punto decimal)
- Nombres con tildes correctas y en formato Nombre Apellido (mismo nombre en todos los cortes).

## Reglas
- Solo usar capturas de la contienda completa: Prefectura con CANTÓN (TODOS);
  Alcaldía con el cantón y CIRCUNSCRIPCIÓN (TODOS). No mezclar un cantón dentro de la serie provincial.
- Si el % de actas y los votos son iguales al último corte, no agregar (sería un punto repetido).
- Si un recuadro emergente tapa datos, pedir otra captura.
- Después de generar, revisar el PNG y reportar al usuario una tabla corta con los cambios.
- Requiere Python 3 + matplotlib (`pip install matplotlib`).
