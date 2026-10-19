(() => {
    // ============================================================
    // ELEMENTOS DEL FORMULARIO
    // ============================================================

    const canvas = document.getElementById("canvasFirma");
    const contexto = canvas.getContext("2d");
    const formulario = canvas.closest("form");

    const firmaDatos = document.getElementById("firmaDatos");
    const empleadoSelect = document.getElementById("empleado");
    const modalidadSelect = document.getElementById("modalidad");

    const botonEntrada = document.getElementById("botonEntrada");
    const botonSalida = document.getElementById("botonSalida");

    const csrfToken = formulario.querySelector(
        'input[name="csrf_token"]'
    ).value;

    let dibujando = false;
    let firmaRealizada = false;
    let enviandoFichaje = false;
    let botonPulsado = null;


    // ============================================================
    // FIRMA
    // ============================================================

    canvas.addEventListener("mousedown", function (evento) {
        dibujando = true;
        firmaRealizada = true;

        contexto.beginPath();
        contexto.moveTo(
            evento.offsetX,
            evento.offsetY
        );
    });


    canvas.addEventListener("mousemove", function (evento) {
        if (!dibujando) {
            return;
        }

        contexto.lineTo(
            evento.offsetX,
            evento.offsetY
        );

        contexto.lineWidth = 2;
        contexto.lineCap = "round";
        contexto.stroke();
    });


    canvas.addEventListener("mouseup", function () {
        dibujando = false;
    });


    canvas.addEventListener("mouseleave", function () {
        dibujando = false;
    });


    document.getElementById(
        "borrarFirma"
    ).addEventListener(
        "click",
        function () {
            contexto.clearRect(
                0,
                0,
                canvas.width,
                canvas.height
            );

            firmaRealizada = false;
            firmaDatos.value = "";
        }
    );


    // ============================================================
    // UTILIDADES WEBAUTHN
    // ============================================================

    function base64UrlAUint8Array(valor) {
        const padding = "=".repeat(
            (4 - valor.length % 4) % 4
        );

        const base64 = (
            valor
                .replace(/-/g, "+")
                .replace(/_/g, "/")
            + padding
        );

        const binario = atob(base64);

        return Uint8Array.from(
            binario,
            caracter => caracter.charCodeAt(0)
        );
    }


    function arrayBufferABase64Url(buffer) {
        const bytes = new Uint8Array(buffer);

        let binario = "";

        for (const byte of bytes) {
            binario += String.fromCharCode(byte);
        }

        return btoa(binario)
            .replace(/\+/g, "-")
            .replace(/\//g, "_")
            .replace(/=+$/g, "");
    }


    function prepararOpcionesAutenticacion(publicKey) {
        publicKey.challenge = base64UrlAUint8Array(
            publicKey.challenge
        );

        if (
            Array.isArray(
                publicKey.allowCredentials
            )
        ) {
            publicKey.allowCredentials =
                publicKey.allowCredentials.map(
                    credencial => ({
                        ...credencial,

                        id: base64UrlAUint8Array(
                            credencial.id
                        ),
                    })
                );
        }

        return publicKey;
    }


    function serializarCredencial(credencial) {
        return {
            id: credencial.id,

            rawId: arrayBufferABase64Url(
                credencial.rawId
            ),

            type: credencial.type,

            response: {
                authenticatorData:
                    arrayBufferABase64Url(
                        credencial.response
                            .authenticatorData
                    ),

                clientDataJSON:
                    arrayBufferABase64Url(
                        credencial.response
                            .clientDataJSON
                    ),

                signature:
                    arrayBufferABase64Url(
                        credencial.response
                            .signature
                    ),

                userHandle:
                    credencial.response.userHandle
                        ? arrayBufferABase64Url(
                            credencial.response
                                .userHandle
                        )
                        : null,
            },

            clientExtensionResults:
                credencial.getClientExtensionResults(),
        };
    }


    // ============================================================
    // ESTADO VISUAL
    // ============================================================

    function bloquearBotones() {
        botonEntrada.disabled = true;
        botonSalida.disabled = true;
    }


    function restaurarEstadoBotones() {
        if (
            typeof window.actualizarEstadoEmpleado
            === "function"
        ) {
            window.actualizarEstadoEmpleado();
            return;
        }

        botonEntrada.disabled = false;
        botonSalida.disabled = false;
    }


    function mostrarError(mensaje) {
        alert(mensaje);
    }


    // ============================================================
    // PETICIONES WEBAUTHN
    // ============================================================

    
    async function solicitarOpciones(
    empleadoId,
    tipo,
    modalidad
) {
    const partesRuta = window.location.pathname
        .split("/")
        .filter(Boolean);

    let urlOpciones =
        "/webauthn/autenticacion/opciones";

    if (
        partesRuta[0] === "e"
        && partesRuta[1]
    ) {
        const slug = encodeURIComponent(
            partesRuta[1]
        );

        urlOpciones =
            `/e/${slug}/webauthn/autenticacion/opciones`;
    }

    const respuesta = await fetch(
        urlOpciones,
        {
            method: "POST",

            headers: {
                "Content-Type":
                    "application/json",

                "X-CSRFToken":
                    csrfToken,
            },

            body: JSON.stringify({
                empleado_id:
                    empleadoId,

                tipo:
                    tipo,

                modalidad:
                    modalidad,

                origen:
                    "dispositivo_personal",
            }),
        }
    );

    const datos = await respuesta.json();

    if (
        !respuesta.ok
        || !datos.ok
    ) {
        throw new Error(
            datos.error
            || datos.mensaje
            || "No se pudo iniciar la verificación."
        );
    }

    return datos;
}



    async function verificarPasskey(
        token,
        credencial
    ) {
        const respuesta = await fetch(
            "/webauthn/autenticacion/verificar",
            {
                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json",

                    "X-CSRFToken":
                        csrfToken,
                },

                body: JSON.stringify({
                    token:
                        token,

                    credential:
                        credencial,
                }),
            }
        );

        const datos = await respuesta.json();

        if (
            !respuesta.ok
            || !datos.ok
        ) {
            throw new Error(
                datos.error
                || datos.mensaje
                || "No se pudo verificar la identidad."
            );
        }

        return datos;
    }


    // ============================================================
    // ENVÍO FINAL DEL FORMULARIO
    // ============================================================

    function enviarFormularioAutorizado(
        tipo,
        token
    ) {
        let inputTipo = formulario.querySelector(
            'input[name="tipo"][data-webauthn="true"]'
        );

        if (!inputTipo) {
            inputTipo = document.createElement(
                "input"
            );

            inputTipo.type = "hidden";
            inputTipo.name = "tipo";
            inputTipo.dataset.webauthn = "true";

            formulario.appendChild(
                inputTipo
            );
        }

        inputTipo.value = tipo;


        let inputAutorizacion =
            formulario.querySelector(
                'input[name="autorizacion_fichaje"]'
            );

        if (!inputAutorizacion) {
            inputAutorizacion =
                document.createElement(
                    "input"
                );

            inputAutorizacion.type =
                "hidden";

            inputAutorizacion.name =
                "autorizacion_fichaje";

            formulario.appendChild(
                inputAutorizacion
            );
        }

        inputAutorizacion.value = token;

        firmaDatos.value = canvas.toDataURL(
            "image/png"
        );

        enviandoFichaje = true;

        formulario.submit();
    }


    // ============================================================
    // BOTÓN PULSADO
    // ============================================================

    botonEntrada.addEventListener(
        "click",
        function () {
            botonPulsado = "entrada";
        }
    );


    botonSalida.addEventListener(
        "click",
        function () {
            botonPulsado = "salida";
        }
    );


    // ============================================================
    // FICHAJE
    // ============================================================

    formulario.addEventListener(
        "submit",
        async function (evento) {
            if (enviandoFichaje) {
                return;
            }

            evento.preventDefault();

            const submitter = evento.submitter;

            const tipo = (
                submitter
                && submitter.name === "tipo"
            )
                ? submitter.value
                : botonPulsado;


            if (
                tipo !== "entrada"
                && tipo !== "salida"
            ) {
                mostrarError(
                    "No se ha podido determinar "
                    + "el tipo de fichaje."
                );

                return;
            }


            const empleadoId =
                empleadoSelect.value;

            if (!empleadoId) {
                mostrarError(
                    "Debes seleccionar un empleado."
                );

                return;
            }


            if (!firmaRealizada) {
                mostrarError(
                    "Debes firmar antes de realizar "
                    + "el fichaje."
                );

                return;
            }


            const modalidad =
                modalidadSelect.value;

            if (
                tipo === "entrada"
                && (
                    modalidad !== "presencial"
                    && modalidad !== "teletrabajo"
                )
            ) {
                mostrarError(
                    "Debes seleccionar una modalidad "
                    + "de trabajo."
                );

                return;
            }


            if (
                !window.PublicKeyCredential
                || !navigator.credentials
            ) {
                mostrarError(
                    "Este navegador no es compatible "
                    + "con la identificación mediante passkey."
                );

                return;
            }


            bloquearBotones();


            try {
                // 1. El servidor genera un desafío
                // asociado al empleado y al fichaje.
                const opcionesServidor =
                    await solicitarOpciones(
                        empleadoId,
                        tipo,
                        modalidad
                    );


                // 2. Convertimos los campos WebAuthn
                // Base64URL en ArrayBuffer.
                const publicKey =
                    prepararOpcionesAutenticacion(
                        opcionesServidor.publicKey
                    );


                // 3. El navegador solicita la passkey.
                // Aquí debe aparecer Windows Hello.
                const credencial =
                    await navigator.credentials.get({
                        publicKey:
                            publicKey,
                    });


                if (!credencial) {
                    throw new Error(
                        "No se obtuvo ninguna passkey."
                    );
                }


                // 4. Convertimos la respuesta del
                // autenticador a JSON.
                const credencialSerializada =
                    serializarCredencial(
                        credencial
                    );


                // 5. El servidor verifica
                // criptográficamente la identidad.
                const verificacion =
                    await verificarPasskey(
                        opcionesServidor.token,
                        credencialSerializada
                    );


                // 6. Solo si WebAuthn ha sido correcto
                // enviamos finalmente /fichar.
                enviarFormularioAutorizado(
                    tipo,
                    verificacion.token
                );

            } catch (error) {
                restaurarEstadoBotones();

                if (
                    error
                    && error.name
                        === "NotAllowedError"
                ) {
                    mostrarError(
                        "La identificación fue cancelada "
                        + "o no pudo completarse."
                    );

                    return;
                }

                console.error(
                    "Error durante el fichaje WebAuthn:",
                    error
                );

                mostrarError(
                    error.message
                    || "No se pudo verificar tu identidad."
                );
            }
        }
    );
})();