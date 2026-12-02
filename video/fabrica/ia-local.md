# Video con IA gratis en la compu (opcional)

Uno de los reels de referencia mostraba cómo generar video con IA **gratis y en tu propia compu**, en lugar de pagar unos USD 130 por mes: el modelo abierto **Wan 2.2** dentro de **ComfyUI**, manejado por Claude con un servidor MCP. Describís la toma ("un celu viejo saliendo de un cajón, luz cálida") y la arma.

## ¿Sirve para ReDeck?

Para **tomas de relleno**, sí: el cajón, un escritorio de noche, un celu prendiéndose. Para **la app**, no: lo que se muestra de ReDeck tiene que ser la captura real (ver `estilo.md`). Un video generado de "la app" sería un invento.

## ¿Anda en esta compu?

Probablemente no de forma práctica. Esta compu tiene una **Radeon RX 570** y un Ryzen 3 3200G:

- Wan 2.2 está pensado para placas **NVIDIA con mucha memoria de video**. La versión chica (5B) necesita una placa de gama alta para tardar minutos y no horas.
- En AMD con Windows, ComfyUI anda con soluciones alternativas (DirectML o ZLUDA), mucho más lento y con más problemas.

**Alternativas:**

1. Grabar la toma con el celu (lo más rápido y lo más creíble).
2. Usar Wan 2.2 en una compu con NVIDIA o en un servicio en la nube por hora, solo para las tomas de relleno.
3. Clips libres de derechos (Pexels, Pixabay) para el fondo.

## Si algún día tenés la placa

1. Instalar ComfyUI (versión portable para Windows) y descargar Wan 2.2 TI2V-5B desde su página oficial.
2. Sumar un servidor MCP de ComfyUI a Claude Code para que pueda mandarle las tomas.
3. Generar a 720p, 5 segundos por toma, y pasar cada clip por `npx hyperframes media-treatment` para que coincida con el resto del reel.

Antes de instalar algo, revisá la licencia del modelo y de cada nodo de ComfyUI, y bajá todo de sus páginas oficiales.
