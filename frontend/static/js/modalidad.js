const selectorEmpleado =
    document.getElementById("empleado");

const campoModalidad =
    document.getElementById("campoModalidad");

const selectorModalidad =
    document.getElementById("modalidad");

const botonEntrada =
    document.getElementById("botonEntrada");

const botonSalida =
    document.getElementById("botonSalida");

const estadoEmpleado =
    document.getElementById("estadoEmpleado");

const textoEstado =
    document.getElementById("textoEstado");


function actualizarEstadoEmpleado() {

    const opcionSeleccionada =
        selectorEmpleado.options[
            selectorEmpleado.selectedIndex
        ];


    // No hay empleado seleccionado
    if (!selectorEmpleado.value) {

        estadoEmpleado.hidden = true;

        campoModalidad.hidden = false;

        selectorModalidad.disabled = false;
        selectorModalidad.required = false;
        selectorModalidad.value = "";

        botonEntrada.disabled = true;
        botonSalida.disabled = true;

        return;
    }


    const ultimoTipo =
        opcionSeleccionada.dataset.ultimoTipo;

    const ultimaModalidad =
        opcionSeleccionada.dataset.modalidad;

    estadoEmpleado.hidden = false;


    // El empleado tiene una jornada abierta.
    if (ultimoTipo === "entrada") {

        textoEstado.textContent =
            "Jornada en curso · "
            + obtenerNombreModalidad(
                ultimaModalidad
            );

        campoModalidad.hidden = true;

        selectorModalidad.disabled = true;
        selectorModalidad.required = false;

        botonEntrada.disabled = true;
        botonSalida.disabled = false;

        return;
    }


    // El empleado no tiene jornada abierta.
    textoEstado.textContent =
        "Sin jornada activa";

    campoModalidad.hidden = false;

    selectorModalidad.disabled = false;
    selectorModalidad.required = true;

    botonEntrada.disabled = false;
    botonSalida.disabled = true;
}


function obtenerNombreModalidad(
    modalidad
) {

    if (modalidad === "presencial") {
        return "Presencial";
    }

    if (modalidad === "teletrabajo") {
        return "Teletrabajo";
    }

    return "Sin especificar";
}


selectorEmpleado.addEventListener(
    "change",
    actualizarEstadoEmpleado
);


// Ejecutamos la función al cargar la página.
// El navegador puede conservar el empleado
// seleccionado después de una redirección.
actualizarEstadoEmpleado();


// Firma.js utiliza esta función para restaurar
// correctamente los botones si Windows Hello
// se cancela o la autenticación falla.
window.actualizarEstadoEmpleado =
    actualizarEstadoEmpleado;