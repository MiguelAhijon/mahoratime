// Actualiza la fecha y hora de la pantalla
function actualizarReloj() {

    // Obtenemos la fecha y hora actual
    const ahora = new Date();

    // Escribimos la fecha en el elemento con id="fecha"
    document.getElementById("fecha").textContent =
        ahora.toLocaleDateString("es-ES");

    // Escribimos la hora en el elemento con id="hora"
    document.getElementById("hora").textContent =
        ahora.toLocaleTimeString("es-ES");
}

// Mostramos el reloj nada más cargar la página
actualizarReloj();

// Actualizamos el reloj cada segundo
setInterval(actualizarReloj, 1000);