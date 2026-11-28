# Atajo «Guardar salud» (automático, gratis)

Cada mañana guarda una línea con los datos de **ayer** en
`iCloud Drive/Atajos/salud_diaria.csv`, que puedes ver en la app Archivos.

```
2026-11-27;8423;512;34;55;48;7,2
fecha;pasos;kcal activas;min ejercicio;FC reposo;VFC;sueño
```

> Los nombres de las acciones pueden variar un poco según tu versión de iOS.
> En el buscador de acciones escribe la palabra clave en **negrita**.

## 1. Crear el atajo

En la app **Atajos**, toca **+** y llámalo `Guardar salud`. Después añade estas acciones en orden:

**Fechas**
1. **Fecha** → «Fecha actual».
2. **Ajustar fecha** → «Obtener inicio del día» de *Fecha*. Toca el resultado, *Renombrar* → `Hoy0`.
3. **Ajustar fecha** → «Restar 1 días» de `Hoy0`. Renómbralo `Ayer0`.

**Una métrica (repite este bloque 5 veces)**

4. **Buscar muestras de salud** (Find Health Samples):
   - Tipo: **Pasos**
   - Filtro: *Fecha de inicio* **está entre** `Ayer0` y `Hoy0`
   - *(Opcional, si llevas el Watch todo el día)* añade el filtro *Fuente* **es** tu Apple Watch. Así iPhone y Watch no se suman dos veces.
5. **Calcular estadísticas** → **Suma** de *Muestras de salud*. Renómbralo `Pasos`.

Repite los pasos 4 y 5 con:

| Tipo de muestra | Estadística | Nombre de la variable |
|---|---|---|
| Energía activa | Suma | `Kcal` |
| Minutos de ejercicio | Suma | `Ejercicio` |
| Frecuencia cardiaca en reposo | Promedio | `FCReposo` |
| Variabilidad de la frecuencia cardiaca | Promedio | `VFC` |

**Sueño (la noche que acaba hoy por la mañana)**

6. **Buscar muestras de salud**:
   - Tipo: **Análisis del sueño**
   - Filtro: *Fecha de finalización* **está después de** `Hoy0`
   - Filtro: *Valor* **no es** «En cama». Si te deja otra condición, añade también *Valor* **no es** «Despierto».
7. **Obtener detalles de muestras de salud** → **Duración**.
8. **Calcular estadísticas** → **Suma**. Renómbralo `Sueño`.

   El script convierte el resultado a horas, venga en segundos, minutos u horas.

**Escribir la línea**

9. **Formatear fecha** → `Ayer0`, formato *Personalizado* `yyyy-MM-dd`.
10. **Texto**, escrito así, todo en una línea y separado por `;`:
    `Fecha formateada;Pasos;Kcal;Ejercicio;FCReposo;VFC;Sueño`
    Cada nombre se inserta como variable: mantén el dedo y elige *Seleccionar variable*.
11. **Añadir al archivo de texto**:
    - Archivo: `Atajos/salud_diaria.csv` (si no existe, se crea)
    - Activa *Crear línea nueva*.

Pulsa ▶︎ una vez a mano. Te pedirá permiso para leer Salud: **permite todos** los tipos. Después mira en Archivos que se ha creado la línea.

## 2. Hacerlo automático

En Atajos, ve a **Automatización** → **+** → **Hora del día**:
- **08:30, diariamente**
- Marca **Ejecutar inmediatamente** y desactiva *Notificar al ejecutar*.
- Acción: **Ejecutar atajo** → `Guardar salud`.

⚠️ **Importante:** iOS bloquea los datos de Salud mientras el iPhone está bloqueado. Si a esa hora tienes el móvil bloqueado, el atajo fallará o escribirá ceros. Tienes dos opciones:
- Usar el disparador **Alarma → Al detenerse** (sueles desbloquear justo después), o
- usar **App → Al abrir** con una app que abras cada mañana, por ejemplo Mail o WhatsApp.

Si un día se ejecuta dos veces, no pasa nada: el script se queda con la última línea de cada fecha.

## 3. Leer los datos

Pasa `salud_diaria.csv` a tu ordenador (o súbelo aquí al chat) y ejecuta:

```
python3 salud.py salud_diaria.csv            # últimos 30 días
python3 salud.py salud_diaria.csv --dias 90
```
