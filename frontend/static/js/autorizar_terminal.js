(() => {
    "use strict";


    // ========================================================
    // ELEMENTOS
    // ========================================================

    const tokenInput = document.getElementById(
        "tokenAutorizacion"
    );

    const csrfInput = document.getElementById(
        "csrfTokenAutorizacion"
    );

    const boton = document.getElementById(
        "botonVerificarPasskey"
    );

    const estado = document.getElementById(
        "estadoAutorizacion"
    );

    const mensaje = document.getElementById(
        "mensajeAutorizacion"
    );

    const tituloMensaje = document.getElementById(
        "tituloMensajeAutorizacion"
    );

    const textoMensaje = document.getElementById(
        "textoMensajeAutorizacion"
    );


    // Si la página ya corresponde a una autorización
    // verificada, el botón no existirá.

    if (
        !tokenInput
        || !csrfInput
    ) {
        return;
    }


    const token = tokenInput.value;
    const csrfToken = csrfInput.value;


    // ========================================================
    // BASE64URL
    // ========================================================

    function base64UrlAArrayBuffer(valor) {
        const base64 = (
            valor
                .replace(/-/g, "+")
                .replace(/_/g, "/")
        );

        const relleno = (
            "=".repeat(
                (4 - base64.length % 4) % 4
            )
        );

        const binario = window.atob(
            base64 + relleno
        );

        const bytes = new Uint8Array(
            binario.length
        );


        for (
            let i = 0;
            i < binario.length;
            i += 1
        ) {
            bytes[i] = (
                binario.charCodeAt(i)
            );
        }


        return bytes.buffer;
    }


    function arrayBufferABase64Url(buffer) {
        const bytes = new Uint8Array(
            buffer
        );

        let binario = "";


        for (
            let i = 0;
            i < bytes.byteLength;
            i += 1
        ) {
            binario += String.fromCharCode(
                bytes[i]
            );
        }


        return window.btoa(
            binario
        )
            .replace(/\+/g, "-")
            .replace(/\//g, "_")
            .replace(/=+$/g, "");
    }


    // ========================================================
    // PREPARAR OPCIONES DEL NAVEGADOR
    // ========================================================

    function prepararOpcionesWebAuthn(
        publicKey
    ) {
        const opciones = {
            ...publicKey,
        };


        opciones.challenge = (
            base64UrlAArrayBuffer(
                publicKey.challenge
            )
        );


        if (
            Array.isArray(
                publicKey.allowCredentials
            )
        ) {
            opciones.allowCredentials = (
                publicKey.allowCredentials.map(
                    (credencial) => ({
                        ...credencial,

                        id: base64UrlAArrayBuffer(
                            credencial.id
                        ),
                    })
                )
            );
        }


        return opciones;
    }


    // ========================================================
    // SERIALIZAR CREDENCIAL
    // ========================================================

    function serializarCredencial(
        credencial
    ) {
        return {
            id: credencial.id,

            rawId: arrayBufferABase64Url(
                credencial.rawId
            ),

            type: credencial.type,

            response: {
                authenticatorData: (
                    arrayBufferABase64Url(
                        credencial.response
                            .authenticatorData
                    )
                ),

                clientDataJSON: (
                    arrayBufferABase64Url(
                        credencial.response
                            .clientDataJSON
                    )
                ),

                signature: (
                    arrayBufferABase64Url(
                        credencial.response
                            .signature
                    )
                ),

                userHandle: (
                    credencial.response.userHandle
                        ? arrayBufferABase64Url(
                            credencial.response
                                .userHandle
                        )
                        : null
                ),
            },

            clientExtensionResults: (
                credencial.getClientExtensionResults
                    ? credencial
                        .getClientExtensionResults()
                    : {}
            ),
        };
    }


    // ========================================================
    // MENSAJES
    // ========================================================

    function mostrarMensaje(
        titulo,
        texto
    ) {
        if (!mensaje) {
            return;
        }

        mensaje.hidden = false;

        if (tituloMensaje) {
            tituloMensaje.textContent = titulo;
        }

        if (textoMensaje) {
            textoMensaje.textContent = texto;
        }
    }


    function establecerEstado(
        texto
    ) {
        if (!estado) {
            return;
        }

        estado.innerHTML = (
            "<span></span> "
            + texto
        );
    }


    // ========================================================
    // SOLICITAR OPCIONES AL SERVIDOR
    // ========================================================

    async function obtenerOpciones() {
        const respuesta = await fetch(
            "/webauthn/terminal/opciones",
            {
                method: "POST",

                headers: {
                    "Content-Type": (
                        "application/json"
                    ),

                    "Accept": (
                        "application/json"
                    ),

                    "X-CSRFToken": csrfToken,
                },

                body: JSON.stringify({
                    token: token,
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
                || (
                    "No se pudo preparar "
                    + "la verificación."
                )
            );
        }


        return datos;
    }


    // ========================================================
    // ENVIAR CREDENCIAL AL SERVIDOR
    // ========================================================

    async function verificarCredencial(
        credencial
    ) {
        const respuesta = await fetch(
            "/webauthn/autenticacion/verificar",
            {
                method: "POST",

                headers: {
                    "Content-Type": (
                        "application/json"
                    ),

                    "Accept": (
                        "application/json"
                    ),

                    "X-CSRFToken": csrfToken,
                },

                body: JSON.stringify({
                    token: token,

                    credential: (
                        serializarCredencial(
                            credencial
                        )
                    ),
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
                || (
                    "No se pudo verificar "
                    + "la identidad."
                )
            );
        }


        return datos;
    }


    // ========================================================
    // FLUJO COMPLETO
    // ========================================================

    async function verificarPasskey() {
        if (!boton) {
            return;
        }


        // ----------------------------------------------------
        // COMPROBAR SOPORTE
        // ----------------------------------------------------

        if (
            !window.PublicKeyCredential
            || !navigator.credentials
        ) {
            mostrarMensaje(
                "Dispositivo no compatible",
                (
                    "Este navegador no permite "
                    + "utilizar passkeys."
                )
            );

            return;
        }


        boton.disabled = true;

        establecerEstado(
            "Preparando"
        );

        mostrarMensaje(
            "Preparando verificación",
            (
                "Estamos preparando una solicitud "
                + "segura para tu passkey."
            )
        );


        try {
            // ------------------------------------------------
            // OPCIONES DEL SERVIDOR
            // ------------------------------------------------

            const datosOpciones = (
                await obtenerOpciones()
            );


            const publicKey = (
                prepararOpcionesWebAuthn(
                    datosOpciones.publicKey
                )
            );


            establecerEstado(
                "Verificando"
            );


            mostrarMensaje(
                "Confirma tu identidad",
                (
                    "Utiliza la passkey de este "
                    + "empleado cuando el dispositivo "
                    + "te lo solicite."
                )
            );


            // ------------------------------------------------
            // NAVEGADOR / SISTEMA OPERATIVO
            // ------------------------------------------------

            const credencial = (
                await navigator.credentials.get({
                    publicKey: publicKey,
                })
            );


            if (!credencial) {
                throw new Error(
                    "No se recibió ninguna passkey."
                );
            }


            // ------------------------------------------------
            // VERIFICACIÓN DEL SERVIDOR
            // ------------------------------------------------

            await verificarCredencial(
                credencial
            );


            // ------------------------------------------------
            // CORRECTO
            // ------------------------------------------------

            establecerEstado(
                "Verificado"
            );


            mostrarMensaje(
                "Identidad verificada",
                (
                    "La identidad se ha verificado "
                    + "correctamente. Puedes volver "
                    + "al terminal compartido."
                )
            );


            boton.hidden = true;


        } catch (error) {
            console.error(
                error
            );


            establecerEstado(
                "Pendiente"
            );


            let mensajeError = (
                error.message
                || (
                    "No se pudo completar "
                    + "la verificación."
                )
            );


            if (
                error.name === "NotAllowedError"
            ) {
                mensajeError = (
                    "La verificación fue cancelada "
                    + "o no se completó a tiempo."
                );
            }


            if (
                error.name === "SecurityError"
            ) {
                mensajeError = (
                    "El navegador ha bloqueado "
                    + "WebAuthn por la configuración "
                    + "de seguridad del sitio."
                );
            }


            mostrarMensaje(
                "No se pudo verificar",
                mensajeError
            );


            boton.disabled = false;
        }
    }


    // ========================================================
    // EVENTO
    // ========================================================

    if (boton) {
        boton.addEventListener(
            "click",
            verificarPasskey
        );
    }

})();