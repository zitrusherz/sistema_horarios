| Horas | Lunes | Martes | Miércoles | Jueves | Viernes | Sábado | Domingo |
|:------|:------|:-------|:----------|:-------|:--------|:-------|:--------|
| 00:00 |       |        |           |        |         |        |         |
| 01:00 |       |        |           |        |         |        |         |
| 02:00 |       |        |           |        |         |        |         |
| 03:00 |       |        |           |        |         |        |         |
| 04:00 |       |        |           |        |         |        |         |
| 05:00 |       |        |           |        |         |        |         |
| 06:00 |       |        |           |        |         |        |         |
| 07:00 |       |        |           |        |         |        |         |
| 08:00 |       |        |           |        |         |        |         |
| 09:00 |       |        |           |        |         |        |         |
| 10:00 |       |        |           |        |         |        |         |
| 11:00 |       |        |           |        |         |        |         |
| 12:00 |       |        |           |        |         |        |         |
| 13:00 |       |        |           |        |         |        |         |
| 14:00 |       |        |           |        |         |        |         |
| 15:00 |       |        |           |        |         |        |         |
| 16:00 |       |        |           |        |         |        |         |
| 17:00 |       |        |           |        |         |        |         |
| 18:00 |       |        |           |        |         |        |         |
| 19:00 |       |        |           |        |         |        |         |
| 20:00 |       |        |           |        |         |        |         |
| 21:00 |       |        |           |        |         |        |         |
| 22:00 |       |        |           |        |         |        |         |
| 23:00 |       |        |           |        |         |        |         |
| 24:00 |       |        |           |        |         |        |         |


| Horas | Lunes | Martes | Miércoles | Jueves | Viernes | Sábado |
|:------|:------|:-------|:----------|:-------|:--------|:-------|
| 00:00 |       |        |           |        |         |        |
| 01:00 |       |        |           |        |         |        |
| 02:00 |       |        |           |        |         |        |
| 03:00 |       |        |           |        |         |        |
| 04:00 |       |        |           |        |         |        |
| 05:00 |       |        |           |        |         |        |
| 06:00 |       |        |           |        |         |        |
| 07:00 |       |        |           |        |         |        |
| 08:00 |       |        |           |        |         |        |
| 09:00 |       |        |           |        |         |        |
| 10:00 |       |        |           |        |         |        |
| 11:00 |       |        |           |        |         |        |
| 12:00 |       |        |           |        |         |        |
| 13:00 |       |        |           |        |         |        |
| 14:00 |       |        |           |        |         |        |
| 15:00 |       |        |           |        |         |        |
| 16:00 |       |        |           |        |         |        |
| 17:00 |       |        |           |        |         |        |
| 18:00 |       |        |           |        |         |        |
| 19:00 |       |        |           |        |         |        |
| 20:00 |       |        |           |        |         |        |
| 21:00 |       |        |           |        |         |        |
| 22:00 |       |        |           |        |         |        |
| 23:00 |       |        |           |        |         |        |
| 24:00 |       |        |           |        |         |        |


| Horas | Lunes | Martes | Miércoles | Jueves | Viernes | Sábado |
|:------|:------|:-------|:----------|:-------|:--------|:-------|
| 08:00 |       |        |           |        |         |        |
| 09:00 |       |        |           |        |         |        |
| 10:00 |       |        |           |        |         |        |
| 11:00 |       |        |           |        |         |        |
| 12:00 |       |        |           |        |         |        |
| 13:00 |       |        |           |        |         |        |
| 14:00 |       |        |           |        |         |        |
| 15:00 |       |        |           |        |         |        |
| 16:00 |       |        |           |        |         |        |
| 17:00 |       |        |           |        |         |        |
| 18:00 |       |        |           |        |         |        |
| 19:00 |       |        |           |        |         |        |
| 20:00 |       |        |           |        |         |        |
| 21:00 |       |        |           |        |         |        |
| 22:00 |       |        |           |        |         |        |
| 23:00 |       |        |           |        |         |        |

Reducción del bitset original, antes era 8640 (lunes-sábado completo). Ahora es 5400 de lunes a sabado desde las 08:00
hasta las 23:00, asumiendo que no hay clases antes de las 8am ni después de las 11pm.
Esto reduce el tamaño del bitset y mejora la eficiencia en memoria y procesamiento.
Según la granularidad de lo que se busca será tan grande o pequeño el bitset.
Granularidad actual = Minuto
Rango horario = Lunes 08:00 a Sábado 23:00
Días = Lunes a Sábado
Ecuación general =  Granularidad * Horas_por_día * Días_por_semana
Ecuación específica = 60 minuto * 15 horas * 6 días = 5400 minutos
