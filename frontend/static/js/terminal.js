(() => {
    "use strict";


    // ========================================================
    // ELEMENTOS
    // ========================================================

    const empleado = document.getElementById(
        "empleadoTerminal"
    );

    const modalidad = document.getElementById(
        "modalidadTerminal"
    );

    const campoModalidad = document.getElementById(
        "campoModalidadTerminal"
    );

    const estado = document.getElementById(
        "estadoEmpleadoTerminal"
    );

    const textoEstado = document.getElementById(
        "textoEstadoTerminal"
    );

    const botonEntrada = document.getElementById(
        "botonEntradaTerminal"
    );

    const botonSalida = document.getElementById(
        "botonSalidaTerminal"
    );

    const canvas = document.getElementById(
        "canvasFirmaTerminal"
    );

    const borrarFirma = document.getElementById(
        "borrarFirmaTerminal"
    );

    const firmaDatos = document.getElementById(
        "firmaDatosTerminal"
    );

    const placeholderFirma = document.getElementById(
        "placeholderFirmaTerminal"
    );

    const csrfToken = document.getElementById(
        "csrfTokenTerminal"
    );
    const terminalToken = document.getElementById(
    "terminalToken"
    );


    // ========================================================
    // ELEMENTOS DEL QR
    // ========================================================

    const panelQr = document.getElementById(
        "panelQrTerminal"
    );

    const imagenQr = document.getElementById(
        "imagenQrTerminal"
    );

    const nombreQr = document.getElementById(
        "nombreQrTerminal"
    );

    const movimientoQr = document.getElementById(
        "movimientoQrTerminal"
    );

    const contadorQr = document.getElementById(
        "contadorQrTerminal"
    );

    const textoQr = document.getElementById(
        "textoQrTerminal"
    );

    const estadoQr = document.getElementById(
        "estadoQrTerminal"
    );

    const cancelarQr = document.getElementById(
        "cancelarQrTerminal"
    );


    // ========================================================
    // COMPROBACIÓN INICIAL
    // ========================================================

    if (
        !empleado
        || !modalidad
        || !campoModalidad
        || !estado
        || !textoEstado
        || !botonEntrada
        || !botonSalida
        || !canvas
        || !borrarFirma
        || !firmaDatos
        || !csrfToken
        || !terminalToken
        || !terminalToken.value
        || !panelQr
        || !imagenQr
        || !nombreQr
        || !movimientoQr
        || !contadorQr
        || !textoQr
        || !estadoQr
        || !cancelarQr
    ) {
        console.error(
            "No se han encontrado todos los elementos "
            + "necesarios del terminal."
        );

        return;
    }


    // ========================================================
    // ESTADO INTERNO
    // ========================================================

    const contexto = canvas.getContext(
        "2d"
    );

    let dibujando = false;
    let firmaRealizada = false;

    let solicitudActiva = null;

    let intervaloContador = null;
    let intervaloEstado = null;

    let segundosRestantes = 0;
    let enviandoFichaje = false;


    contexto.lineWidth = 2;
    contexto.lineCap = "round";
    contexto.lineJoin = "round";
    contexto.strokeStyle = "#111827";


    // ========================================================
    // FIRMA
    // ========================================================

    function obtenerPosicion(evento) {
        const rect = canvas.getBoundingClientRect();

        let clienteX;
        let clienteY;

        if (
            evento.touches
            && evento.touches.length > 0
        ) {
            clienteX = (
                evento.touches[0].clientX
            );

            clienteY = (
                evento.touches[0].clientY
            );

        } else {
            clienteX = evento.clientX;
            clienteY = evento.clientY;
        }


        return {
            x: (
                clienteX - rect.left
            ) * (
                canvas.width / rect.width
            ),

            y: (
                clienteY - rect.top
            ) * (
                canvas.height / rect.height
            ),
        };
    }


    function comenzarFirma(evento) {
        if (solicitudActiva) {
            return;
        }

        evento.preventDefault();

        dibujando = true;

        const posicion = obtenerPosicion(
            evento
        );

        contexto.beginPath();

        contexto.moveTo(
            posicion.x,
            posicion.y
        );
    }


    function dibujarFirma(evento) {
        if (
            !dibujando
            || solicitudActiva
        ) {
            return;
        }

        evento.preventDefault();

        const posicion = obtenerPosicion(
            evento
        );

        contexto.lineTo(
            posicion.x,
            posicion.y
        );

        contexto.stroke();

        firmaRealizada = true;

        firmaDatos.value = (
            canvas.toDataURL(
                "image/png"
            )
        );

        if (placeholderFirma) {
            placeholderFirma.style.display = (
                "none"
            );
        }

        actualizarEstado();
    }


    function terminarFirma(evento) {
        if (!dibujando) {
            return;
        }

        if (evento) {
            evento.preventDefault();
        }

        dibujando = false;

        contexto.closePath();

        if (firmaRealizada) {
            firmaDatos.value = (
                canvas.toDataURL(
                    "image/png"
                )
            );
        }

        actualizarEstado();
    }


    function limpiarFirma() {
        if (solicitudActiva) {
            return;
        }

        contexto.clearRect(
            0,
            0,
            canvas.width,
            canvas.height
        );

        firmaRealizada = false;

        firmaDatos.value = "";

        if (placeholderFirma) {
            placeholderFirma.style.display = "";
        }

        actualizarEstado();
    }


    canvas.addEventListener(
        "mousedown",
        comenzarFirma
    );

    canvas.addEventListener(
        "mousemove",
        dibujarFirma
    );

    window.addEventListener(
        "mouseup",
        terminarFirma
    );


    canvas.addEventListener(
        "touchstart",
        comenzarFirma,
        {
            passive: false,
        }
    );

    canvas.addEventListener(
        "touchmove",
        dibujarFirma,
        {
            passive: false,
        }
    );

    canvas.addEventListener(
        "touchend",
        terminarFirma,
        {
            passive: false,
        }
    );


    borrarFirma.addEventListener(
        "click",
        limpiarFirma
    );


    // ========================================================
    // ESTADO DEL EMPLEADO
    // ========================================================

    function bloquearBotones() {
        botonEntrada.disabled = true;
        botonSalida.disabled = true;
    }


    function actualizarEstado() {
        bloquearBotones();

        if (solicitudActiva) {
            return;
        }


        const opcion = (
            empleado.options[
                empleado.selectedIndex
            ]
        );


        // ----------------------------------------------------
        // SIN EMPLEADO
        // ----------------------------------------------------

        if (!empleado.value) {
            estado.hidden = true;

            campoModalidad.hidden = false;

            modalidad.disabled = false;
            modalidad.value = "";

            return;
        }


        const ultimoTipo = (
            opcion.dataset.ultimoTipo || ""
        );

        const ultimaModalidad = (
            opcion.dataset.modalidad || ""
        );


        estado.hidden = false;


        // ----------------------------------------------------
        // PRIMER FICHAJE
        // ----------------------------------------------------

        if (!ultimoTipo) {
            textoEstado.textContent = (
                "No hay una jornada abierta. "
                + "Debes registrar una entrada."
            );

            campoModalidad.hidden = false;

            modalidad.disabled = false;

            botonEntrada.disabled = (
                !modalidad.value
                || !firmaRealizada
            );

            botonSalida.disabled = true;

            return;
        }


        // ----------------------------------------------------
        // JORNADA ABIERTA
        // ----------------------------------------------------

        if (ultimoTipo === "entrada") {
            const textoModalidad = (
                ultimaModalidad === "teletrabajo"
                    ? "Teletrabajo"
                    : "Presencial"
            );

            textoEstado.textContent = (
                "Jornada abierta · "
                + textoModalidad
                + ". Debes registrar la salida."
            );

            modalidad.value = ultimaModalidad;

            modalidad.disabled = true;

            campoModalidad.hidden = true;

            botonEntrada.disabled = true;

            botonSalida.disabled = (
                !firmaRealizada
            );

            return;
        }


        // ----------------------------------------------------
        // JORNADA CERRADA
        // ----------------------------------------------------

        textoEstado.textContent = (
            "La última jornada está cerrada. "
            + "Puedes registrar una nueva entrada."
        );

        campoModalidad.hidden = false;

        modalidad.disabled = false;

        botonEntrada.disabled = (
            !modalidad.value
            || !firmaRealizada
        );

        botonSalida.disabled = true;
    }


    // ========================================================
    // UTILIDADES QR
    // ========================================================

    function formatearTiempo(segundos) {
        const minutos = Math.floor(
            segundos / 60
        );

        const resto = (
            segundos % 60
        );

        return (
            String(
                minutos
            ).padStart(
                2,
                "0"
            )
            + ":"
            + String(
                resto
            ).padStart(
                2,
                "0"
            )
        );
    }


    function detenerIntervalos() {
        if (intervaloContador) {
            clearInterval(
                intervaloContador
            );

            intervaloContador = null;
        }


        if (intervaloEstado) {
            clearInterval(
                intervaloEstado
            );

            intervaloEstado = null;
        }
    }


    // ========================================================
    // CERRAR / CANCELAR SOLICITUD
    // ========================================================

    function cerrarSolicitud() {
        detenerIntervalos();

        solicitudActiva = null;
        enviandoFichaje = false;

        panelQr.hidden = true;

        imagenQr.src = "";

        empleado.disabled = false;

        borrarFirma.disabled = false;


        const opcion = (
            empleado.options[
                empleado.selectedIndex
            ]
        );


        if (
            empleado.value
            && opcion
            && opcion.dataset.ultimoTipo
                === "entrada"
        ) {
            modalidad.disabled = true;

        } else {
            modalidad.disabled = false;
        }


        actualizarEstado();
    }


    // ========================================================
    // SOLICITUD CADUCADA
    // ========================================================

    function solicitudCaducada() {
        detenerIntervalos();

        contadorQr.textContent = "00:00";

        textoQr.textContent = (
            "La autorización ha caducado. "
            + "Genera un nuevo código QR."
        );

        estadoQr.innerHTML = (
            "<span></span> Caducado"
        );


        solicitudActiva = null;
        enviandoFichaje = false;

        empleado.disabled = false;

        borrarFirma.disabled = false;

        actualizarEstado();
    }


    // ========================================================
    // COMPLETAR FICHAJE TRAS VERIFICAR LA IDENTIDAD
    // ========================================================

    function completarFichaje() {
        if (!solicitudActiva || enviandoFichaje) {
            return;
        }

        enviandoFichaje = true;

        textoQr.textContent = (
            "Identidad verificada. "
            + "Registrando el fichaje..."
        );

        estadoQr.innerHTML = (
            "<span></span> Registrando"
        );

        contadorQr.textContent = "✓";

        const formulario = document.createElement("form");
        formulario.method = "POST";
        formulario.action = "/fichar";
        formulario.hidden = true;

        const campos = {
            empleado: solicitudActiva.empleadoId,
            tipo: solicitudActiva.tipo,
            firma: solicitudActiva.firma,
            modalidad: solicitudActiva.modalidad,
            autorizacion_fichaje: solicitudActiva.token,
            csrf_token: csrfToken.value,
        };

        Object.entries(campos).forEach(
            ([nombre, valor]) => {
                const campo = document.createElement("input");
                campo.type = "hidden";
                campo.name = nombre;
                campo.value = (
                    valor === null || valor === undefined
                        ? ""
                        : String(valor)
                );
                formulario.appendChild(campo);
            }
        );

        document.body.appendChild(formulario);
        formulario.submit();
    }


    // ========================================================
    // CONSULTAR ESTADO EN EL SERVIDOR
    // ========================================================

    async function consultarEstado() {
        if (!solicitudActiva) {
            return;
        }


        try {
            const respuesta = await fetch(
                solicitudActiva.urlEstado,
                {
                    method: "GET",

                    headers: {
                        "Accept": (
                            "application/json"
                        ),
                    },

                    cache: "no-store",
                }
            );


            if (!respuesta.ok) {
                return;
            }


            const datos = (
                await respuesta.json()
            );


            if (!solicitudActiva) {
                return;
            }


            if (
                datos.estado === "pendiente"
            ) {
                return;
            }


            // ------------------------------------------------
            // VERIFICADO
            // ------------------------------------------------

            if (
                datos.estado === "verificado"
            ) {
                detenerIntervalos();

                textoQr.textContent = (
                    "Identidad verificada "
                    + "correctamente."
                );

                estadoQr.innerHTML = (
                    "<span></span> Verificado"
                );

                contadorQr.textContent = "✓";

                completarFichaje();

                return;
            }


            // ------------------------------------------------
            // CADUCADO
            // ------------------------------------------------

            if (
                datos.estado === "caducado"
            ) {
                solicitudCaducada();

                return;
            }


            // ------------------------------------------------
            // USADO
            // ------------------------------------------------

            if (
                datos.estado === "usado"
            ) {
                detenerIntervalos();

                textoQr.textContent = (
                    "El fichaje ha sido "
                    + "completado."
                );

                estadoQr.innerHTML = (
                    "<span></span> Completado"
                );

                contadorQr.textContent = "✓";
            }

        } catch (error) {
            console.error(
                "No se pudo consultar "
                + "el estado del fichaje:",
                error
            );
        }
    }


    // ========================================================
    // TEMPORIZADOR
    // ========================================================

    function iniciarTemporizador() {
        contadorQr.textContent = (
            formatearTiempo(
                segundosRestantes
            )
        );


        intervaloContador = setInterval(
            () => {
                segundosRestantes -= 1;


                if (
                    segundosRestantes <= 0
                ) {
                    solicitudCaducada();

                    return;
                }


                contadorQr.textContent = (
                    formatearTiempo(
                        segundosRestantes
                    )
                );
            },
            1000
        );
    }


    // ========================================================
    // CREAR SOLICITUD
    // ========================================================

    async function crearSolicitud(tipo) {
        if (
            solicitudActiva
            || !firmaRealizada
            || !empleado.value
        ) {
            return;
        }


        if (
            tipo === "entrada"
            && !modalidad.value
        ) {
            return;
        }


        bloquearBotones();


        try {
            const urlCrearDesafio = (
                "/terminal/"
                + encodeURIComponent(
                     terminalToken.value
                )
                + "/desafio"
            );

            const respuesta = await fetch(
                 urlCrearDesafio,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": (
                            "application/json"
                        ),

                        "Accept": (
                            "application/json"
                        ),

                        "X-CSRFToken": (
                            csrfToken.value
                        ),
                    },

                    body: JSON.stringify({
                        empleado_id: Number(
                            empleado.value
                        ),

                        tipo: tipo,

                        modalidad: (
                            tipo === "entrada"
                                ? modalidad.value
                                : ""
                        ),
                    }),
                }
            );


            let datos;

            try {
                datos = (
                    await respuesta.json()
                );

            } catch (error) {
                throw new Error(
                    "El servidor ha devuelto "
                    + "una respuesta no válida."
                );
            }


            if (
                !respuesta.ok
                || !datos.ok
            ) {
                throw new Error(
                    datos.error
                    || (
                        "No se pudo crear "
                        + "la autorización."
                    )
                );
            }


            // ------------------------------------------------
            // GUARDAR SOLICITUD
            // ------------------------------------------------

            solicitudActiva = {
                token: datos.token,

                tipo: datos.tipo,

                empleadoId: Number(
                    empleado.value
                ),

                modalidad: (
                    datos.tipo === "entrada"
                        ? modalidad.value
                        : ""
                ),

                firma: firmaDatos.value,

                urlEstado: (
                    datos.url_estado
                ),
            };

            enviandoFichaje = false;


            segundosRestantes = (
                datos.expira_en_segundos
            );


            // ------------------------------------------------
            // INFORMACIÓN VISUAL
            // ------------------------------------------------

            nombreQr.textContent = (
                datos.empleado.nombre
            );


            if (
                datos.tipo === "entrada"
            ) {
                const modalidadTexto = (
                    datos.modalidad
                        === "teletrabajo"
                        ? "Teletrabajo"
                        : "Presencial"
                );

                movimientoQr.textContent = (
                    "Entrada · "
                    + modalidadTexto
                );

            } else {
                movimientoQr.textContent = (
                    "Salida"
                );
            }


            // ------------------------------------------------
            // CARGAR QR
            // ------------------------------------------------

            imagenQr.src = (
                datos.url_qr
                + "?t="
                + Date.now()
            );


            // ------------------------------------------------
            // ESTADO INICIAL
            // ------------------------------------------------

            textoQr.textContent = (
                "Esperando verificación "
                + "desde el móvil..."
            );

            estadoQr.innerHTML = (
                "<span></span> Esperando"
            );

            panelQr.hidden = false;


            // ------------------------------------------------
            // BLOQUEAR DATOS MIENTRAS EXISTE SOLICITUD
            // ------------------------------------------------

            empleado.disabled = true;

            modalidad.disabled = true;

            borrarFirma.disabled = true;


            panelQr.scrollIntoView({
                behavior: "smooth",
                block: "nearest",
            });


            // ------------------------------------------------
            // TEMPORIZADOR + POLLING
            // ------------------------------------------------

            iniciarTemporizador();


            intervaloEstado = setInterval(
                consultarEstado,
                2000
            );


            // Primera consulta inmediata.

            consultarEstado();

        } catch (error) {
            console.error(
                error
            );

            alert(
                error.message
                || (
                    "No se pudo generar "
                    + "el código QR."
                )
            );


            solicitudActiva = null;

            actualizarEstado();
        }
    }


    // ========================================================
    // EVENTOS
    // ========================================================

    empleado.addEventListener(
        "change",
        () => {
            limpiarFirma();

            actualizarEstado();
        }
    );


    modalidad.addEventListener(
        "change",
        actualizarEstado
    );


    botonEntrada.addEventListener(
        "click",
        () => {
            crearSolicitud(
                "entrada"
            );
        }
    );


    botonSalida.addEventListener(
        "click",
        () => {
            crearSolicitud(
                "salida"
            );
        }
    );


    cancelarQr.addEventListener(
        "click",
        cerrarSolicitud
    );


    // ========================================================
    // ESTADO INICIAL
    // ========================================================

    actualizarEstado();
})();